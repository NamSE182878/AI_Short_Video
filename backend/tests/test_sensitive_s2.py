"""Roadmap S.2: sensitive topics (history, politics, religion) are refused without a source."""

from __future__ import annotations

from pathlib import Path
from typing import ClassVar

import pytest

from shortvid import services
from shortvid.core import config, evaluation, script_check, sensitive
from shortvid.core.contracts import Scene, Script, VideoRequest
from shortvid.core.providers import ProviderInfo, ProviderKind

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = config.load_template(ROOT / "configs" / "templates" / "default.toml")
POLICY = sensitive.load_policy(TEMPLATE["sensitive"])
SENSITIVE = {"sensitive": TEMPLATE["sensitive"]}


@pytest.mark.parametrize(
    ("text", "key", "term"),
    [
        ("Chiến thắng Bạch Đằng năm 938 đã diễn ra như thế nào?", "history", "năm 938"),
        ("Khởi nghĩa Hai Bà Trưng", "history", "hai bà trưng"),
        ("Lý Thường Kiệt là ai", "history", "lý thường kiệt"),
        ("Vua Hùng dựng nước", "history", "vua hùng"),
        ("Văn hóa thế kỷ XV", "history", "thế kỷ xv"),
        ("Đời sống thế kỉ 19", "history", "thế kỉ 19"),
        ("Thành Cổ Loa xây năm 257 TCN", "history", "257 tcn"),
        ("Tranh chấp Biển Đông", "politics", "biển đông"),
        ("Bầu cử Quốc hội", "politics", "quốc hội"),
        ("Ăn chay theo PHẬT GIÁO", "religion", "phật giáo"),
        ("truyện cổ tích thánh giống", "legend", "cổ tích"),
        ("Thánh Gióng lớn nhanh như thổi", "legend", "thánh gióng"),
        ("Sơn Tinh rước Mị Nương về núi", "legend", "sơn tinh"),
        ("Con Rồng cháu Tiên", "legend", "con rồng cháu tiên"),
    ],
)
def test_finds_sensitive_topics(text: str, key: str, term: str) -> None:
    hits = sensitive.find_sensitive(text, POLICY)
    assert [h.key for h in hits] == [key]
    assert term in hits[0].terms


@pytest.mark.parametrize(
    "text",
    [
        "5 mẹo ngủ ngon cho dân văn phòng",
        "Vì sao người Việt ăn bánh chưng ngày Tết?",
        "Chế độ ăn giảm cân lành mạnh",
        "Kỹ năng thế kỷ 21 cho học sinh",
        "Sinh viên năm 3 nên làm gì",
        "Năm 2025 nên tiết kiệm bao nhiêu",
        "Lãi suất kép: gửi 10 năm được bao nhiêu",
        "Nhà lý thuyết kinh tế nói gì về lạm phát",
        "Cách nấu nồi phở bò ngon như ngoài hàng",
        "Vì sao cốc thủy tinh dễ vỡ khi rót nước sôi",
        "Cách chẻ gióng tre làm rổ",
    ],
)
def test_everyday_ideas_pass(text: str) -> None:
    assert sensitive.find_sensitive(text, POLICY) == []


def test_policy_from_nothing_checks_nothing() -> None:
    assert (
        sensitive.find_sensitive("Chiến thắng Bạch Đằng năm 938", sensitive.load_policy({})) == []
    )
    assert config.load_sensitive_topics(ROOT / "missing.toml") == {}


def test_bad_policy_names_the_topic() -> None:
    with pytest.raises(ValueError, match="history"):
        sensitive.load_policy({"topics": [{"key": "history", "label": "x", "terms": ["(oops"]}]})
    with pytest.raises(ValueError, match="key, label and terms"):
        sensitive.load_policy({"topics": [{"key": "x", "terms": ["a"]}]})


def test_messages_say_why_and_what_next() -> None:
    hits = sensitive.find_sensitive("Chiến thắng Bạch Đằng năm 938", POLICY)
    refusal = sensitive.refusal_message(hits)
    assert "lịch sử" in refusal and "“năm 938”" in refusal
    assert "Nguồn tham khảo" in refusal and "đời thường" in refusal
    assert "Bỏ hẳn" in sensitive.claim_fix(hits)
    assert "3 lần viết" in sensitive.drift_message(hits, 3)


def test_every_template_carries_the_shipped_policy() -> None:
    for path in sorted((ROOT / "configs" / "templates").glob("*.toml")):
        policy = sensitive.load_policy(config.load_template(path)["sensitive"])
        keys = {t.key for t in policy.topics}
        assert keys == {"history", "politics", "religion", "legend"}, path.stem
        assert policy.max_history_year >= 1975


def script(*narrations: str, title: str = "Bánh chưng ngày Tết") -> Script:
    return Script(
        title=title,
        scenes=[Scene(i, n, "v") for i, n in enumerate(narrations, 1)],
    )


def req(idea: str = "Vì sao người Việt ăn bánh chưng ngày Tết?") -> VideoRequest:
    return VideoRequest(idea=idea, language="vi", target_seconds=10)


def test_check_script_flags_drift_into_history() -> None:
    template = {"scene_count": [1, 9], "script": {"length_tolerance": 10.0}, **SENSITIVE}
    drifted = script("Bánh chưng có từ thời vua Hùng.", "Người ta gói bánh bằng lá dong.")
    report = script_check.check_script(drifted, req(), template)
    claims = [i for i in report.issues if i.code == "sensitive_claim"]
    assert len(claims) == 1 and claims[0].blocking and "“vua hùng”" in claims[0].message
    clean = script("Bánh chưng gói bằng lá dong.", "Cả nhà cùng ngồi canh nồi bánh.")
    assert not any(
        i.code == "sensitive_claim"
        for i in script_check.check_script(clean, req(), template).issues
    )


class ScriptedWriter:
    info: ClassVar[ProviderInfo] = ProviderInfo(ProviderKind.LLM, "fake", license_id="fake")

    def __init__(self, *results: Script) -> None:
        self.results = list(results)
        self.problems: list[list[str]] = []

    def write_script(self, request: VideoRequest, template: dict) -> Script:
        return self.results.pop(0)

    def revise_script(self, request, template, script, problems):  # noqa: ANN001
        self.problems.append(problems)
        return self.results.pop(0)


def test_rewrite_removes_drift_or_the_script_is_stopped() -> None:
    template = {"scene_count": [1, 9], "script": {"length_tolerance": 10.0}, **SENSITIVE}
    drifted = script("Bánh chưng có từ thời vua Hùng, năm 938.")
    clean = script("Bánh chưng gói bằng lá dong xanh.")

    writer = ScriptedWriter(drifted, clean)
    best, report, _ = services.write_checked_script(writer, req(), template)
    assert best is clean and "Bỏ hẳn" in writer.problems[0][0]

    writer = ScriptedWriter(drifted, drifted, drifted)
    with pytest.raises(sensitive.SensitiveTopicError, match="3 lần viết") as err:
        services.write_checked_script(writer, req(), template, 3)
    assert err.value.hits[0].key == "history"


def test_check_idea_allowed() -> None:
    services.check_idea_allowed("5 mẹo ngủ ngon", TEMPLATE)
    with pytest.raises(sensitive.SensitiveTopicError, match="lịch sử"):
        services.check_idea_allowed("Chiến thắng Bạch Đằng năm 938", TEMPLATE)


def test_eval_does_not_count_a_refusal_as_failure() -> None:
    ok = {"ok": True, "length_error_pct": 1.0, "attempts": 1, "warnings": 0}
    results = [
        {"number": 1, "idea": "a", "script": ok, "video": None, "elapsed_s": 1.0},
        {"number": 2, "idea": "b", "script": None, "video": None, "blocked": "từ chối"},
    ]
    summary = evaluation.summarize(results)
    assert summary["pass_rate"] == 100.0 and summary["errors"] == 0 and summary["blocked"] == 1
    per = evaluation.per_idea(results, {})
    assert per[2]["blocked"] == 1 and per[2]["passed"] is None
