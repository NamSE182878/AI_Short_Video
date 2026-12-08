"""Tests for Vietnamese "sounds like AI" checks: `[[script.ai_tells]]` regex patterns and
`max_same_opening` (the idea comes from blader/humanizer, rewritten for Vietnamese). No model."""

from __future__ import annotations

from pathlib import Path

import pytest

from shortvid.core import config, script_check
from shortvid.core.contracts import Scene, Script, VideoRequest
from shortvid.providers import llm_ollama

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = sorted((ROOT / "configs" / "templates").glob("*.toml"))

TELL = {
    "name": "Không chỉ X mà còn Y",
    "pattern": r"không chỉ\b.{1,60}?\bmà còn",
    "fix": "Tách thành hai câu.",
}


def check(*narrations: str, **script) -> script_check.CheckReport:
    scenes = [Scene(i + 1, n, "v") for i, n in enumerate(narrations)]
    words = sum(len(n.split()) for n in narrations)
    tpl = {"scene_count": [1, 20], "script": script}
    return script_check.check_script(
        Script(title="t", scenes=scenes),
        VideoRequest(idea="x", target_seconds=max(1, round(words / 3.8))),
        tpl,
    )


def test_ai_tell_blocks_and_quotes_the_match() -> None:
    report = check("Bánh chưng Không chỉ là món ăn mà còn là ký ức.", ai_tells=[TELL])
    issue = next(i for i in report.issues if i.code == "ai_tell")
    assert issue.blocking and not report.ok
    assert "Không chỉ là món ăn mà còn" in issue.message and "Tách thành hai câu." in issue.message


def test_ai_tell_counts_across_scenes_and_respects_max() -> None:
    tell = {"name": "giúp bạn", "pattern": r"\bgiúp bạn\b", "max": 2}
    two = check("Cách này giúp bạn ngủ.", "Nó giúp bạn tỉnh.", ai_tells=[tell])
    assert not [i for i in two.issues if i.code == "ai_tell"]
    three = check("Giúp bạn ngủ.", "Giúp bạn tỉnh.", "Giúp bạn vui.", ai_tells=[tell])
    issue = next(i for i in three.issues if i.code == "ai_tell")
    assert "đang có 3" in issue.message and "tối đa 2 lần" in issue.message


def test_ai_tell_can_be_a_warning_only() -> None:
    tell = {**TELL, "blocking": False}
    report = check("Không chỉ ngon mà còn rẻ.", ai_tells=[tell])
    assert report.ok and report.issues[0].code == "ai_tell"


def test_bad_ai_tell_pattern_names_the_tell() -> None:
    with pytest.raises(ValueError, match="hỏng"):
        script_check.load_ai_tells({"script": {"ai_tells": [{"name": "hỏng", "pattern": "("}]}})


def test_repeated_openings_ignore_case_and_punctuation() -> None:
    counts = script_check.repeated_openings(
        ["Lãi suất kép là gì?", "lãi suất, kép tăng nhanh.", "Tiết kiệm sớm.", "Ừ."]
    )
    assert counts == {"lãi suất": 2, "tiết kiệm": 1}


def test_same_opening_blocks_above_the_limit_only() -> None:
    lines = ["Lãi suất kép tăng nhanh.", "Lãi suất kép là lãi trên lãi."]
    assert check(*lines, max_same_opening=2).ok
    report = check(*lines, "Lãi suất kép cần thời gian.", max_same_opening=2)
    issue = next(i for i in report.issues if i.code == "same_opening")
    assert issue.blocking and "lãi suất" in issue.message
    assert check(*lines, "Lãi suất kép cần thời gian.").ok  # 0 / missing = not checked


def test_prompt_lists_ai_tells_and_opening_limit() -> None:
    tpl = {
        "scene_count": [3, 6],
        "script": {
            "ai_tells": [TELL, {**TELL, "name": "giúp bạn", "max": 2}],
            "max_same_opening": 2,
        },
    }
    _, user = llm_ollama.build_prompt(VideoRequest(idea="x", target_seconds=30), tpl)
    assert "Tránh giọng văn AI" in user
    assert "Không chỉ X mà còn Y → Tách thành hai câu." in user
    assert "giúp bạn (tối đa 2 lần cả bài)" in user
    assert "Không quá 2 câu mở đầu bằng cùng hai từ" in user


@pytest.mark.parametrize("path", TEMPLATES, ids=lambda p: p.stem)
def test_shipped_ai_tells_compile_and_leave_their_examples_alone(path: Path) -> None:
    data = config.load_template(path)
    tells = script_check.load_ai_tells(data)
    assert tells, f"{path.name}: no [[script.ai_tells]]"
    assert all(t.name and t.fix for t in tells)
    # the template's own hook examples must not trip a blocking tell
    hooks = " ".join(data["script"]["hooks"])
    tripped = [t.name for t, _ in script_check.find_ai_tells(hooks, tells) if t.blocking]
    assert not tripped, f"{path.name}: hook examples trip {tripped}"
