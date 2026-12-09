"""Roadmap S.5: the writer's model judges each script sentence against the user's source."""

from __future__ import annotations

import json
from pathlib import Path
from typing import ClassVar

import pytest

from shortvid import services
from shortvid.core import config, grounding, script_check, sensitive
from shortvid.core.contracts import Scene, Script, VideoRequest
from shortvid.core.grounding import SentenceVerdict
from shortvid.core.providers import ProviderInfo, ProviderKind, SourceChecker
from shortvid.providers import llm_ollama

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = config.load_template(ROOT / "configs" / "templates" / "education.toml")
IDEA = "Chiến thắng Bạch Đằng năm 938"
SOURCE = (
    "Theo sách giáo khoa Lịch sử 6. Năm 938, Ngô Quyền chỉ huy quân dân đánh tan quân Nam Hán "
    "trên sông Bạch Đằng. Ông cho cắm cọc gỗ đầu bịt sắt xuống lòng sông, lợi dụng thủy triều "
    "lên xuống. Khi nước triều rút, thuyền giặc mắc cọc, vỡ nhiều. Chiến thắng đã chấm dứt hơn "
    "một nghìn năm Bắc thuộc. Năm 939, Ngô Quyền xưng vương, đóng đô ở Cổ Loa."
)
GOOD = "Năm 938, Ngô Quyền đánh tan quân Nam Hán trên sông Bạch Đằng."
BAD = "Chiến thắng giúp dân tộc tự chủ suốt hơn một nghìn năm."
HOOK = "Vì sao quân Nam Hán thua?"


def script(*narrations: str) -> Script:
    return Script(title="Bạch Đằng", scenes=[Scene(i, n, "v") for i, n in enumerate(narrations, 1)])


def req(source: str = SOURCE, seconds: int = 10) -> VideoRequest:
    return VideoRequest(idea=IDEA, language="vi", target_seconds=seconds, source=source)


# --------------------------------------------------------------------------- core helpers


def test_flagged_verdicts_keep_real_sentences_worst_first() -> None:
    verdicts = [
        SentenceVerdict(0, grounding.SUPPORTED),
        SentenceVerdict(1, grounding.NOT_IN_SOURCE, "thêm"),
        SentenceVerdict(1, grounding.CONTRADICTS, "ngược"),
        SentenceVerdict(2, grounding.NOT_IN_SOURCE),
        SentenceVerdict(7, grounding.CONTRADICTS),  # no such sentence
    ]
    flagged = grounding.flagged_verdicts(verdicts, 3)
    assert [(v.index, v.verdict) for v in flagged] == [
        (1, grounding.CONTRADICTS),
        (2, grounding.NOT_IN_SOURCE),
    ]


def test_fix_message_quotes_the_sentence_and_its_scene() -> None:
    sentences = [(1, GOOD), (3, BAD)]
    msg = grounding.sentence_fix_message(
        [SentenceVerdict(1, grounding.CONTRADICTS, "nguồn nói chấm dứt.")], sentences
    )
    assert f"cảnh 3: “{BAD}” — nói khác với nguồn (nguồn nói chấm dứt)" in msg
    assert GOOD not in msg


def test_script_sentences_in_reading_order() -> None:
    assert script_check.script_sentences(script(f"{HOOK} {GOOD}", BAD)) == [
        (1, HOOK),
        (1, GOOD),
        (2, BAD),
    ]


# --------------------------------------------------------------------------- Ollama adapter


def test_prompt_numbers_sentences_after_the_source() -> None:
    prompt = llm_ollama.source_check_prompt([GOOD, BAD], SOURCE)
    assert prompt.index("NGUỒN") < prompt.index(f"1. {GOOD}") < prompt.index(f"2. {BAD}")


def test_parse_verdicts_maps_labels_and_drops_junk() -> None:
    raw = json.dumps(
        {
            "items": [
                {"id": 1, "bang_chung": "Năm 938…", "ly_do": "khớp", "ket_luan": "dung_nguon"},
                {"id": 2, "bang_chung": "", "ly_do": "đổi nghĩa", "ket_luan": "trai_nguon"},
                {"id": 3, "bang_chung": "", "ly_do": "", "ket_luan": "them_ngoai_nguon"},
                {"id": 9, "ket_luan": "trai_nguon"},  # out of range
                {"id": "x", "ket_luan": "trai_nguon"},  # bad id
                {"id": 1, "ket_luan": "khong_biet"},  # unknown label
            ]
        },
        ensure_ascii=False,
    )
    verdicts = llm_ollama.parse_verdicts(raw, 3)
    assert [(v.index, v.verdict) for v in verdicts] == [
        (0, grounding.SUPPORTED),
        (1, grounding.CONTRADICTS),
        (2, grounding.NOT_IN_SOURCE),
    ]
    assert verdicts[1].reason == "đổi nghĩa"
    assert llm_ollama.parse_verdicts("not json", 3) == []


def test_ollama_writer_is_a_source_checker(monkeypatch) -> None:
    sent: list[dict] = []

    def fake_post(self, path, payload):  # noqa: ANN001
        sent.append(payload)
        answer = {"items": [{"id": 1, "bang_chung": "", "ly_do": "", "ket_luan": "trai_nguon"}]}
        return {"message": {"content": json.dumps(answer)}}

    monkeypatch.setattr(llm_ollama.OllamaScriptWriter, "_post", fake_post)
    writer = llm_ollama.Qwen3_8B()
    assert isinstance(writer, SourceChecker)
    verdicts = writer.check_against_source([BAD], SOURCE)
    assert verdicts == [SentenceVerdict(0, grounding.CONTRADICTS)]
    options = sent[0]["options"]
    assert options["temperature"] == 0.0 and options["num_ctx"] == llm_ollama.SOURCE_NUM_CTX
    assert sent[0]["format"] == llm_ollama.SOURCE_CHECK_SCHEMA
    assert writer.check_against_source([], SOURCE) == [] and len(sent) == 1


# --------------------------------------------------------------------------- services


class JudgingWriter:
    """Writes the given scripts in turn; judges every sentence containing BAD as contradicting."""

    info: ClassVar[ProviderInfo] = ProviderInfo(ProviderKind.LLM, "fake", license_id="fake")

    def __init__(self, *results: Script) -> None:
        self.results = list(results)
        self.judged: list[list[str]] = []
        self.problems: list[list[str]] = []

    def write_script(self, request: VideoRequest, template: dict) -> Script:
        return self.results.pop(0)

    def revise_script(self, request, template, script, problems):  # noqa: ANN001
        self.problems.append(problems)
        return self.results.pop(0)

    def check_against_source(self, sentences: list[str], source: str) -> list[SentenceVerdict]:
        self.judged.append(sentences)
        return [
            SentenceVerdict(i, grounding.CONTRADICTS if s == BAD else grounding.SUPPORTED, "sai")
            for i, s in enumerate(sentences)
        ]


def test_flagged_sentence_is_sent_back_for_a_rewrite() -> None:
    writer = JudgingWriter(script(GOOD, BAD), script(GOOD))  # cutting 1 of 2 is too much
    _, report, attempts = services.write_checked_script(writer, req(seconds=3), TEMPLATE, 3)
    assert report.ok and len(attempts) == 2
    assert writer.judged[0] == [GOOD, BAD]
    assert "unsupported_sentence" in attempts[0]["issues"]
    assert attempts[0]["source_check"][0]["verdict"] == grounding.CONTRADICTS
    assert any(BAD in p for p in writer.problems[0])


def test_sensitive_idea_stops_when_a_sentence_stays_wrong() -> None:
    wrong = script(GOOD, BAD)
    with pytest.raises(sensitive.SensitiveTopicError, match="không đúng với"):
        services.write_checked_script(JudgingWriter(wrong, wrong, wrong), req(), TEMPLATE, 3)


@pytest.mark.parametrize("case", ["no_source", "switched_off", "no_judge"])
def test_judge_runs_only_when_it_makes_sense(case: str) -> None:
    writer = JudgingWriter()
    template = TEMPLATE
    request = req("" if case == "no_source" else SOURCE)
    report = script_check.CheckReport(target_seconds=10)
    if case == "switched_off":
        template = {**TEMPLATE, "grounding": {**TEMPLATE["grounding"], "check_sentences": False}}
    target = object() if case == "no_judge" else writer
    assert (
        services.check_sentences_against_source(target, script(BAD), request, template, report)
        is None
    )
    assert writer.judged == []


def test_sentence_check_is_on_by_default() -> None:
    assert TEMPLATE["grounding"]["check_sentences"] is True


# --------------------------------------------------------------------------- source-mode plan


def test_source_mode_replaces_the_plan_ending_and_hooks() -> None:
    plain = TEMPLATE["script"]
    tpl = grounding.source_mode_template(TEMPLATE)["script"]
    assert any("hiểu" in s["name"].lower() for s in plain["sections"])  # misconception scene
    assert not any("hiểu" in s["name"].lower() for s in tpl["sections"])
    assert "Không tự thêm ý nghĩa" in tpl["ending"] and "hooks" not in tpl
    assert TEMPLATE["script"] is plain and "hooks" in plain  # the original is untouched
    assert grounding.source_mode_template({"script": {"hooks": ["x"]}})["script"]["hooks"]


def test_prompt_and_schema_follow_the_source_mode() -> None:
    _, user = llm_ollama.build_prompt(req(), TEMPLATE)
    assert "Diễn biến" in user and "Ví dụ hoặc hiểu lầm" not in user and "từ 1 đến" in user
    _, plain = llm_ollama.build_prompt(req(""), TEMPLATE)
    assert "Ví dụ hoặc hiểu lầm" in plain and "từ 1 đến" not in plain

    def min_sentences(request: VideoRequest) -> int:
        schema = llm_ollama.script_schema(TEMPLATE, request)
        return schema["properties"]["scenes"]["items"]["properties"]["sentences"]["minItems"]

    assert min_sentences(req()) == 1
    assert min_sentences(req("")) == TEMPLATE["script"]["sentences_per_scene"]


def test_every_attempt_is_judged_even_with_other_problems() -> None:
    writer = JudgingWriter()
    report = script_check.CheckReport(target_seconds=10)
    report.issues.append(script_check.Issue("banned_phrase", "x"))
    services.check_sentences_against_source(writer, script(BAD), req(), TEMPLATE, report)
    assert writer.judged == [[BAD]]
    assert [i.code for i in report.issues] == ["banned_phrase", "unsupported_sentence"]


def test_a_stop_keeps_its_attempts_and_names_only_unsourced_terms() -> None:
    drift = script(f"{GOOD} Sau đó nhà Tống đem quân xâm lược.")  # "nhà tống" is not in SOURCE
    with pytest.raises(sensitive.SensitiveTopicError) as caught:
        services.write_checked_script(JudgingWriter(drift, drift, drift), req(), TEMPLATE, 3)
    assert len(caught.value.attempts) == 3
    assert "nhà tống" in str(caught.value) and "ngô quyền" not in str(caught.value)


# --------------------------------------------------------------------------- pruning

MORE = "Năm 939, Ngô Quyền xưng vương, đóng đô ở Cổ Loa."
STAKES = "Ông cho cắm cọc gỗ đầu bịt sắt xuống lòng sông."


def test_drop_sentences_removes_empty_scenes_and_renumbers() -> None:
    pruned = script_check.drop_sentences(script(f"{HOOK} {GOOD}", BAD, MORE), {(2, BAD)})
    assert [(s.index, s.narration) for s in pruned.scenes] == [(1, f"{HOOK} {GOOD}"), (2, MORE)]


def test_a_few_wrong_sentences_are_cut_without_a_rewrite() -> None:
    writer = JudgingWriter(script(f"{HOOK} {GOOD}", f"{STAKES} {BAD}", MORE))
    kept, report, attempts = services.write_checked_script(writer, req(), TEMPLATE, 3)
    assert BAD not in " ".join(s.narration for s in kept.scenes)
    assert [s.narration for s in kept.scenes][-1] == MORE
    assert "unsupported_sentence" not in [i.code for i in report.issues]
    assert len(attempts) == 1 and attempts[0]["cut_sentences"] == [BAD]
    assert len(writer.judged) == 1 and writer.problems == []


def test_too_much_to_cut_or_switched_off_means_no_pruning() -> None:
    verdicts = [SentenceVerdict(1, grounding.CONTRADICTS)]
    assert services.prune_flagged(script(GOOD, BAD), verdicts, TEMPLATE) is None  # 1/2 left
    three = script(GOOD, BAD, MORE)
    pruned, cut = services.prune_flagged(three, verdicts, TEMPLATE)  # 2/3 left: enough
    assert cut == [BAD] and len(pruned.scenes) == 2
    off = {**TEMPLATE, "grounding": {**TEMPLATE["grounding"], "prune_unsupported": False}}
    assert services.prune_flagged(three, verdicts, off) is None


def test_the_hook_question_is_judged_too() -> None:
    assert services.judged_sentences(script(f"{HOOK} {GOOD}", BAD)) == [
        (1, HOOK),
        (1, GOOD),
        (2, BAD),
    ]
    assert "Câu hỏi cũng phải kiểm" in llm_ollama.SOURCE_CHECK_SYSTEM
