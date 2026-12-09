"""Roadmap S.3: source-grounded writing — names and numbers must come from the user's source."""

from __future__ import annotations

from pathlib import Path
from typing import ClassVar

import pytest

from shortvid import services
from shortvid.core import config, grounding, script_check, sensitive
from shortvid.core.contracts import Scene, Script, VideoRequest
from shortvid.core.providers import ProviderInfo, ProviderKind
from shortvid.providers import llm_ollama

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = config.load_template(ROOT / "configs" / "templates" / "education.toml")
IDEA = "Chiến thắng Bạch Đằng năm 938"
SOURCE = (
    "Theo sách giáo khoa Lịch sử 6. Năm 938, Ngô Quyền chỉ huy quân dân đánh tan quân Nam Hán "
    "trên sông Bạch Đằng. Ông cho cắm cọc gỗ đầu bịt sắt xuống lòng sông, lợi dụng thủy triều "
    "lên xuống. Khi nước triều rút, thuyền giặc mắc cọc, vỡ nhiều. Hoằng Tháo tử trận. Năm 939, "
    "Ngô Quyền xưng vương, đóng đô ở Cổ Loa, mở ra thời kỳ độc lập lâu dài cho đất nước."
)


def test_proper_names_split_on_punctuation_and_skip_sentence_starts() -> None:
    text = "Năm 938, Ngô Quyền đánh quân Nam Hán. Sau Ngô Quyền, Lý Thường Kiệt lên ngôi. Khi đó."
    assert grounding.proper_names(text) == [
        "Ngô Quyền",
        "Nam Hán",
        "Sau Ngô Quyền",
        "Lý Thường Kiệt",
    ]


def test_unsupported_details_finds_new_names_and_numbers() -> None:
    text = (
        "Năm 938, Ngô Quyền đánh quân Nam Hán. Sau Ngô Quyền, Lý Thường Kiệt lên ngôi. "
        "Quân ta có 10.000 người. Người Việt nhớ ơn ông."
    )
    missing = grounding.unsupported_details(text, SOURCE, ["người Việt"])
    assert missing == ["10.000", "Lý Thường Kiệt"]


def test_numbers_match_whatever_the_separator() -> None:
    assert grounding.unsupported_details("Có 1000 thuyền.", "Có 1.000 thuyền.") == []


def test_source_size_limits() -> None:
    assert "quá ngắn" in grounding.source_problem("Wikipedia")
    assert "quá dài" in grounding.source_problem("a" * (grounding.MAX_SOURCE_CHARS + 1))
    assert grounding.source_problem(SOURCE) is None


def test_sensitive_idea_with_a_source_is_allowed() -> None:
    services.check_idea_allowed(IDEA, TEMPLATE, SOURCE)
    with pytest.raises(sensitive.SensitiveTopicError, match="quá ngắn"):
        services.check_idea_allowed(IDEA, TEMPLATE, "sách giáo khoa")
    with pytest.raises(sensitive.SensitiveTopicError, match="Nguồn tham khảo"):
        services.check_idea_allowed(IDEA, TEMPLATE)


def script(*narrations: str, title: str = "Bạch Đằng 938") -> Script:
    return Script(title=title, scenes=[Scene(i, n, "v") for i, n in enumerate(narrations, 1)])


def req(source: str = SOURCE, seconds: int = 60) -> VideoRequest:
    return VideoRequest(idea=IDEA, language="vi", target_seconds=seconds, source=source)


def codes(report: script_check.CheckReport) -> dict[str, bool]:
    return {i.code: i.blocking for i in report.issues}


def test_check_script_with_a_source() -> None:
    grounded = script("Năm 938, Ngô Quyền đánh tan quân Nam Hán trên sông Bạch Đằng.")
    report = script_check.check_script(grounded, req(), TEMPLATE)
    found = codes(report)
    assert "sensitive_claim" not in found and "unsourced_detail" not in found
    assert found.get("too_short") is False  # S.3: shorter is only a warning

    wrong = script("Năm 938, Lý Thường Kiệt đánh quân Tống trên sông Bạch Đằng.")
    report = script_check.check_script(wrong, req(), TEMPLATE)
    claim = next(i for i in report.issues if i.code == "unsourced_detail")
    assert claim.blocking and "“Lý Thường Kiệt”" in claim.message
    sens = next(i for i in report.issues if i.code == "sensitive_claim")
    assert "lý thường kiệt" in sens.message and "bạch đằng" not in sens.message


def test_without_a_source_nothing_changes() -> None:
    report = script_check.check_script(script("Ngô Quyền đánh thắng."), req(""), TEMPLATE)
    found = codes(report)
    assert "unsourced_detail" not in found and found.get("too_short") is True


class ScriptedWriter:
    info: ClassVar[ProviderInfo] = ProviderInfo(ProviderKind.LLM, "fake", license_id="fake")

    def __init__(self, *results: Script) -> None:
        self.results = list(results)

    def write_script(self, request: VideoRequest, template: dict) -> Script:
        return self.results.pop(0)

    def revise_script(self, request, template, script, problems):  # noqa: ANN001
        return self.results.pop(0)


def test_sensitive_idea_stops_when_details_stay_outside_the_source() -> None:
    wrong = script("Năm 938, Ngô Quyền có 20 vạn quân ở sông Bạch Đằng.")
    with pytest.raises(sensitive.SensitiveTopicError, match="không có trong nguồn"):
        services.write_checked_script(ScriptedWriter(wrong, wrong, wrong), req(), TEMPLATE, 3)


def test_prompt_carries_the_source_and_drops_examples() -> None:
    _, user = llm_ollama.build_prompt(req(), TEMPLATE)
    assert "NGUỒN" in user and "Hoằng Tháo tử trận" in user and "viết ngắn hơn" in user
    assert llm_ollama.example_turns(req(), TEMPLATE) == []
    _, plain = llm_ollama.build_prompt(req(""), TEMPLATE)
    assert "NGUỒN" not in plain
    assert llm_ollama.example_turns(req(""), TEMPLATE) != []


def test_writer_widens_the_context_only_with_a_source(monkeypatch) -> None:
    sent: list[dict] = []

    def fake_post(self, path, payload):  # noqa: ANN001
        sent.append(payload["options"])
        return {"message": {"content": '{"title": "t", "scenes": [{"narration": "a"}]}'}}

    monkeypatch.setattr(llm_ollama.OllamaScriptWriter, "_post", fake_post)
    writer = llm_ollama.Qwen3_8B()
    writer.write_script(req(), TEMPLATE)
    writer.write_script(req(""), TEMPLATE)
    assert sent[0]["num_ctx"] == llm_ollama.SOURCE_NUM_CTX and "num_ctx" not in sent[1]


def test_grounding_config_is_attached_to_templates() -> None:
    allowed = TEMPLATE["grounding"]["always_allowed"]
    assert "Tết" in allowed and "Việt Nam" not in allowed  # anachronism in old history
