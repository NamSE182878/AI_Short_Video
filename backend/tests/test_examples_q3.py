"""Tests for roadmap Q.3: example scripts (few-shot) per template — loading, choosing,
the prompt, and the quality bar every shipped example must meet. No model or network."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from shortvid.core import config, evaluation, script_check
from shortvid.core.contracts import Scene, Script, VideoRequest
from shortvid.providers import llm_ollama

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = sorted((ROOT / "configs" / "templates").glob("*.toml"))
EXAMPLE = """idea = "{idea}"
target_seconds = {secs}
status = "{status}"
[[scenes]]
sentences = ["Câu một.", "Câu hai."]
"""


def write_example(folder: Path, name: str, idea: str, secs: int, status: str = "draft") -> None:
    folder.mkdir(parents=True, exist_ok=True)
    text = EXAMPLE.format(idea=idea, secs=secs, status=status)
    (folder / f"{name}.toml").write_text(text, encoding="utf-8")


def test_load_template_attaches_examples_from_the_examples_folder(tmp_path: Path) -> None:
    (tmp_path / "templates").mkdir()
    (tmp_path / "templates" / "demo.toml").write_text('id = "demo"\n', encoding="utf-8")
    write_example(tmp_path / "examples" / "demo", "a", "Ý tưởng A", 30)
    data = config.load_template(tmp_path / "templates" / "demo.toml")
    assert data["examples"] == [
        {
            "id": "a",
            "idea": "Ý tưởng A",
            "title": "",
            "target_seconds": 30,
            "status": "draft",
            "author": "",
            "scenes": [["Câu một.", "Câu hai."]],
        }
    ]


def test_template_without_examples_folder_has_none(tmp_path: Path) -> None:
    path = tmp_path / "x.toml"
    path.write_text('id = "x"\n', encoding="utf-8")
    assert config.load_template(path)["examples"] == []


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ('idea = "a"\nstatus = "maybe"\n[[scenes]]\nsentences = ["x"]\n', "status"),
        ('idea = "a"\n', "scenes"),
        ('idea = "a"\n[[scenes]]\nsentences = []\n', "scenes"),
    ],
)
def test_bad_example_files_are_rejected(tmp_path: Path, text: str, error: str) -> None:
    (tmp_path / "bad.toml").write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match=error):
        config.load_examples(tmp_path)


def test_pick_prefers_approved_then_closest_length() -> None:
    def ex(i: str, status: str, secs: int) -> dict:
        return {"id": i, "status": status, "target_seconds": secs}

    pool = [ex("a", "draft", 30), ex("b", "approved", 60), ex("c", "draft", 45)]
    picked = config.pick_examples(pool, 2, 45)
    assert [e["id"] for e in picked] == ["b", "c"]
    assert config.pick_examples(pool, 0, 45) == []


def example_template(count: int) -> dict:
    return {
        "scene_count": [3, 6],
        "script": {"examples": count},
        "examples": [
            {
                "id": "a",
                "idea": "Giữ rau tươi",
                "title": "Rau tươi",
                "target_seconds": 30,
                "status": "approved",
                "author": "",
                "scenes": [["Câu một.", "Câu hai."], ["Câu ba.", "Câu bốn."]],
            }
        ],
    }


def test_examples_become_earlier_chat_turns_not_prompt_text() -> None:
    tpl = example_template(1)
    request = VideoRequest(idea="x", target_seconds=30)
    turns = llm_ollama.example_turns(request, tpl)
    assert [t["role"] for t in turns] == ["user", "assistant"]
    assert turns[0]["content"] == "Ý tưởng: Giữ rau tươi. Dài khoảng 30 giây."
    answer = json.loads(turns[1]["content"])
    assert answer == {
        "title": "Rau tươi",
        "scenes": [{"sentences": ["Câu một.", "Câu hai."]}, {"sentences": ["Câu ba.", "Câu bốn."]}],
    }
    # pasting examples into the instructions made the 8B model copy them (Q.3 measurement)
    assert "Giữ rau tươi" not in llm_ollama.build_prompt(request, tpl)[1]
    assert llm_ollama.example_turns(request, example_template(0)) == []


def test_writer_and_reviser_send_the_example_turns_before_the_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent = []

    def fake_post(self, path, payload):
        sent.append(payload["messages"])
        return {
            "message": {
                "content": '{"title": "t", "scenes": [{"narration": "x", "visual_prompt": "y"}]}'
            }
        }

    monkeypatch.setattr(llm_ollama.OllamaScriptWriter, "_post", fake_post)
    writer = llm_ollama.Qwen3_8B()
    request = VideoRequest(idea="mèo", target_seconds=30)
    first = writer.write_script(request, example_template(1))
    writer.revise_script(request, example_template(1), first, ["ngắn quá"])
    assert [m["role"] for m in sent[0]] == ["system", "user", "assistant", "user"]
    assert "Ý tưởng: mèo" in sent[0][3]["content"]
    assert [m["role"] for m in sent[1]] == [
        "system",
        "user",
        "assistant",
        "user",
        "assistant",
        "user",
    ]
    assert sent[1][5]["content"].startswith("Kịch bản trên chưa đạt")


# ------------------------------------------------------------------ shipped examples


def shipped() -> list[tuple[str, dict, dict]]:
    out = []
    for path in TEMPLATES:
        tpl = config.load_template(path)
        out += [(path.stem, tpl, ex) for ex in tpl["examples"]]
    return out


@pytest.mark.parametrize("path", TEMPLATES, ids=lambda p: p.stem)
def test_each_template_ships_enough_examples(path: Path) -> None:
    tpl = config.load_template(path)
    assert len(tpl["examples"]) >= 3, path.stem
    assert len(tpl["examples"]) >= tpl["script"].get("examples", 0)


@pytest.mark.parametrize(
    ("template_id", "tpl", "ex"), shipped(), ids=lambda v: v["id"] if isinstance(v, dict) else ""
)
def test_shipped_examples_pass_the_script_check_and_follow_the_plan(
    template_id: str, tpl: dict, ex: dict
) -> None:
    plan = script_check.scene_plan(tpl, ex["target_seconds"])
    assert len(ex["scenes"]) == plan.scenes, "scene count must follow the plan for its length"
    assert all(len(s) == plan.sentences_per_scene for s in ex["scenes"])
    script = Script(
        title=ex["title"],
        scenes=[Scene(i + 1, " ".join(s), "v") for i, s in enumerate(ex["scenes"])],
    )
    request = VideoRequest(idea=ex["idea"], target_seconds=ex["target_seconds"])
    report = script_check.check_script(script, request, tpl)
    assert report.issues == [], f"{template_id}/{ex['id']}: {report.issues}"


def test_shipped_examples_do_not_reuse_eval_topics() -> None:
    """Examples about the fixed eval ideas would make the benchmark reward copying."""
    ideas = evaluation.load_ideas(ROOT / "configs" / "eval" / "ideas.toml")
    topics = ["bạch đằng", "ngô quyền", "bầu trời", "lãi suất", "phở", "bánh chưng", "đà lạt"]
    topics += ["ngủ", "chạy bộ", "lừa đảo", "buổi sáng", "mỗi sáng"]
    topics = [t for t in topics if any(t in i.idea.lower() for i in ideas)]
    assert topics, "keyword list no longer matches the eval ideas"
    for template_id, _, ex in shipped():
        text = " ".join([ex["idea"], ex["title"], *(" ".join(s) for s in ex["scenes"])]).lower()
        assert not [t for t in topics if t in text], f"{template_id}/{ex['id']}"


def test_temperature_comes_from_the_template():
    assert llm_ollama.temperature({}) == llm_ollama.DEFAULT_TEMPERATURE
    assert llm_ollama.temperature({"script": {"temperature": 0.3}}) == 0.3
    for path in TEMPLATES:
        tpl = config.load_template(path)
        assert tpl["script"]["temperature"] <= 0.4, "S.1: low temperature to curb invention"
        rules = " ".join(tpl["script"]["rules"])
        assert "chắc chắn" in rules and "chi tiết thật" not in rules
