"""Tests for roadmap 1.2: script quality checks and the write -> check -> revise loop."""

from __future__ import annotations

from typing import ClassVar

import pytest

from shortvid import services
from shortvid.core import script_check
from shortvid.core.contracts import Scene, Script, VideoRequest
from shortvid.core.providers import ProviderInfo, ProviderKind

TEMPLATE = {"scene_count": [2, 4], "script": {"max_words_per_sentence": 8}}


@pytest.fixture(autouse=True)
def fixed_speaking_rate(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests use 3 words/s so the numbers stay readable, whatever the calibrated rate is."""
    monkeypatch.setitem(script_check.WORDS_PER_SECOND, "vi", 3.0)


def make_script(*narrations: str) -> Script:
    return Script(
        title="t",
        scenes=[
            Scene(index=i, narration=n, visual_prompt="v") for i, n in enumerate(narrations, 1)
        ],
    )


def words(n: int) -> str:
    return " ".join(["một"] * n)


def req(seconds: int = 10) -> VideoRequest:
    return VideoRequest(idea="x", language="vi", target_seconds=seconds)


def test_foreign_chars_detects_cyrillic_and_cjk() -> None:
    assert script_check.foreign_chars("Xin chào các bạn, ngủ ngon!", "vi") == ""
    assert script_check.foreign_chars("Ngủ ngon очень tốt", "vi") == "очень"
    assert script_check.foreign_chars("Ngủ 好 ngon", "vi") == "好"
    assert script_check.foreign_chars("anything 好", "xx") == ""  # unknown language: no check


def test_good_script_passes() -> None:
    # 10 s * 3 words/s = 30 words, split in short sentences
    s = make_script("một hai ba bốn năm. " * 3, "sáu bảy tám chín mười. " * 3)
    report = script_check.check_script(s, req(10), TEMPLATE)
    assert report.ok, report.issues
    assert report.words == 30 and report.estimated_seconds == 10.0


def test_too_short_and_too_long_are_blocking() -> None:
    short = script_check.check_script(make_script("ngắn quá.", "vẫn ngắn."), req(10), TEMPLATE)
    assert [i.code for i in short.issues] == ["too_short"] and not short.ok
    long_text = ". ".join([words(5)] * 12) + "."
    long = script_check.check_script(make_script(long_text, long_text), req(10), TEMPLATE)
    assert "too_long" in [i.code for i in long.issues]


def test_foreign_script_is_blocking_and_names_the_scene() -> None:
    s = make_script(words(15) + ".", words(14) + " привет.")
    report = script_check.check_script(s, req(10), TEMPLATE)
    issue = next(i for i in report.issues if i.code == "foreign_script")
    assert issue.scene == 2 and issue.blocking and "Cảnh 2" in issue.message


def test_soft_issues_do_not_block() -> None:
    long_sentence = words(30)  # one 30-word sentence > 8 max; 1 scene < 2 min
    report = script_check.check_script(make_script(long_sentence), req(10), TEMPLATE)
    codes = {i.code for i in report.issues}
    assert codes == {"scene_count", "long_sentence"}
    assert report.ok


class ScriptedWriter:
    """Fake LLM: returns queued results in order (Script or exception)."""

    info: ClassVar[ProviderInfo] = ProviderInfo(ProviderKind.LLM, "fake", license_id="fake")

    def __init__(self, *results: object) -> None:
        self.results = list(results)
        self.calls: list[tuple[str, list[str]]] = []

    def _next(self) -> Script:
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result  # type: ignore[return-value]

    def write_script(self, request: VideoRequest, template: dict) -> Script:
        self.calls.append(("write", []))
        return self._next()

    def revise_script(self, request, template, script, problems):  # noqa: ANN001
        self.calls.append(("revise", problems))
        return self._next()


GOOD = make_script(words(15) + ".", words(15) + ".")
SHORT = make_script("ngắn.", "ngắn.")


def test_loop_revises_until_ok() -> None:
    writer = ScriptedWriter(SHORT, GOOD)
    script, report, attempts = services.write_checked_script(writer, req(10), TEMPLATE)
    assert script is GOOD and report.ok
    assert [c[0] for c in writer.calls] == ["write", "revise"]
    assert "Viết dài thêm" in writer.calls[1][1][0]
    assert len(attempts) == 2


def test_loop_keeps_best_when_attempts_run_out() -> None:
    worse = make_script("ngắn привет.", "ngắn.")  # too_short + foreign = 2 blocking
    writer = ScriptedWriter(SHORT, worse, worse)
    script, report, attempts = services.write_checked_script(writer, req(10), TEMPLATE, 3)
    assert script is SHORT and report.blocking_count == 1 and len(attempts) == 3


def test_loop_retries_bad_json_then_fails() -> None:
    bad = script_check.ScriptFormatError("bad json")
    writer = ScriptedWriter(bad, GOOD)
    script, _, attempts = services.write_checked_script(writer, req(10), TEMPLATE)
    assert script is GOOD and "format_error" in attempts[0]

    with pytest.raises(script_check.ScriptFormatError, match="3 attempts"):
        services.write_checked_script(ScriptedWriter(bad, bad, bad), req(10), TEMPLATE)


def test_report_to_dict() -> None:
    data = script_check.check_script(SHORT, req(10), TEMPLATE).to_dict()
    assert data["ok"] is False and data["issues"][0]["code"] == "too_short"


def test_loop_prefers_length_closer_to_target_on_tie() -> None:
    shorter = make_script("ngắn.", "ngắn.")  # 2 words
    closer = make_script(words(8) + ".", words(8) + ".")  # 16 words, still too short
    writer = ScriptedWriter(shorter, closer, shorter)
    script, report, _ = services.write_checked_script(writer, req(10), TEMPLATE, 3)
    assert script is closer and not report.ok


def test_too_short_message_lists_scene_word_counts() -> None:
    issue = script_check.check_script(SHORT, req(10), TEMPLATE).issues[0]
    assert "cảnh 1: 1" in issue.message and "mỗi cảnh cần khoảng 15 từ" in issue.message
