"""Source-grounded writing check (roadmap S.3). Stdlib only.

When the user gives a source text, every number and every proper name (a run of capitalised
words) in the script must appear in that source. A deterministic check — the 8B model is not
asked to judge itself (ChatGPT and Gemini both rated self-checks unreliable, 2026-12-09).

Known limit: a sentence that uses the right names with the wrong action passes this check.
S.5 adds a second, model-based layer for that: each sentence is judged against the source
(`SentenceVerdict`, `sentence_fix_message`). It only runs after this deterministic check passes.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

MIN_SOURCE_CHARS = 200
MAX_SOURCE_CHARS = 6000

_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_TOKEN = re.compile(r"\w+|[^\w\s]")  # punctuation ends a name run
_SENTENCE = re.compile(r"[^.!?…\n]+")


def _fold(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def _digits(token: str) -> str:
    """ "1.000" / "1,000" / "1000" are the same number for the check."""
    return re.sub(r"\D", "", token)


def _capitalised(word: str) -> bool:
    return word[0].isupper()


def proper_names(text: str) -> list[str]:
    """Runs of capitalised words ("Ngô Quyền", "Bạch Đằng"). A single capitalised word that only
    starts a sentence ("Khi", "Năm") is not a name; a longer run that starts a sentence keeps
    its first word, and the check also accepts it without that word ("Sau Ngô Quyền")."""
    names = []
    for sentence in _SENTENCE.findall(unicodedata.normalize("NFC", text)):
        words = [m.group(0) for m in _TOKEN.finditer(sentence)]
        run: list[str] = []
        start = 0
        for i, word in enumerate([*words, ""]):
            if word and word[0].isalpha() and _capitalised(word):
                if not run:
                    start = i
                run.append(word)
                continue
            if run and not (start == 0 and len(run) == 1):
                names.append(" ".join(run))
            run = []
    return list(dict.fromkeys(names))


def unsupported_details(text: str, source: str, always_allowed: list[str] = ()) -> list[str]:
    """Numbers and names in `text` that the source does not contain, in order of appearance."""
    folded_source = _fold(source)
    source_numbers = {_digits(n) for n in _NUMBER.findall(source)}
    allowed = {_fold(a) for a in always_allowed}

    def known(name: str) -> bool:
        folded = _fold(name)
        return folded in allowed or folded in folded_source

    missing: list[str] = []
    for number in _NUMBER.findall(text):
        if _digits(number) not in source_numbers:
            missing.append(number)
    for name in proper_names(text):
        rest = name.split(" ", 1)[1] if " " in name else ""
        if known(name) or (rest and _starts_sentence(text, name) and known(rest)):
            continue
        missing.append(name)
    return list(dict.fromkeys(missing))


def _starts_sentence(text: str, name: str) -> bool:
    return any(
        s.strip().startswith(name) for s in _SENTENCE.findall(unicodedata.normalize("NFC", text))
    )


def source_problem(source: str) -> str | None:
    """Why a source cannot be used (Vietnamese), or None when it is fine."""
    size = len(source.strip())
    if size < MIN_SOURCE_CHARS:
        return (
            f"Nguồn tham khảo quá ngắn ({size} ký tự, cần ít nhất {MIN_SOURCE_CHARS}). Dán cả "
            "đoạn văn từ nguồn tin cậy (sách giáo khoa, báo chính thống…), không chỉ tên nguồn."
        )
    if size > MAX_SOURCE_CHARS:
        return (
            f"Nguồn tham khảo quá dài ({size} ký tự, tối đa {MAX_SOURCE_CHARS}). Chỉ dán đoạn "
            "nói đúng về ý tưởng."
        )
    return None


def fix_message(missing: list[str], limit: int = 8) -> str:
    """Rewrite instruction for details that are not in the source."""
    quoted = ", ".join(f"“{m}”" for m in missing[:limit])
    return (
        f"Có chi tiết không có trong nguồn: {quoted}. Chỉ dùng tên, con số, năm có trong nguồn; "
        "bỏ các chi tiết này hoặc nói chung chung hơn. Thiếu ý thì viết ngắn lại, không thêm ý "
        "ngoài nguồn."
    )


def source_mode_template(template: dict) -> dict:
    """S.5: the template to write from when a source is given. `[source_mode]` of the grounding
    config replaces the scene plan (`sections`) and `ending`, and the hook styles are dropped:
    a template's "common misconception" scene or "why it matters" ending is rarely in the source,
    so the model had to invent them (measured 2026-12-09). Unchanged without a source_mode."""
    mode = (template.get("grounding") or {}).get("source_mode") or {}
    if not mode:
        return template
    script = dict(template.get("script", {}))
    if mode.get("sections"):
        script["sections"] = mode["sections"]
    if mode.get("ending"):
        script["ending"] = mode["ending"]
    script.pop("hooks", None)
    return {**template, "script": script}


# ------------------------------------------------------------ S.5: sentence meaning vs source

SUPPORTED = "supported"  # the source says this (other wording is fine)
FRAMING = "framing"  # a hook, question or general remark that states no new fact
NOT_IN_SOURCE = "not_in_source"  # a fact, cause, result or comparison the source does not give
CONTRADICTS = "contradicts"  # says something different from the source
VERDICTS = (SUPPORTED, FRAMING, NOT_IN_SOURCE, CONTRADICTS)
FLAGGED = (CONTRADICTS, NOT_IN_SOURCE)


@dataclass(frozen=True)
class SentenceVerdict:
    """A judge's view of one script sentence. `index` is 0-based into the sentences it was
    given; `evidence` is the source passage it relied on (empty when there is none)."""

    index: int
    verdict: str
    reason: str = ""
    evidence: str = ""

    @property
    def flagged(self) -> bool:
        return self.verdict in FLAGGED


def flagged_verdicts(verdicts: list[SentenceVerdict], count: int) -> list[SentenceVerdict]:
    """Flagged verdicts that point at a real sentence, worst first, one per sentence."""
    seen: set[int] = set()
    out = []
    for v in sorted(verdicts, key=lambda v: FLAGGED.index(v.verdict) if v.flagged else 9):
        if v.flagged and 0 <= v.index < count and v.index not in seen:
            seen.add(v.index)
            out.append(v)
    return out


def sentence_fix_message(
    flagged: list[SentenceVerdict], sentences: list[tuple[int, str]], limit: int = 6
) -> str:
    """Rewrite instruction for sentences a judge found unsupported. `sentences` holds
    (scene index, sentence) pairs, in the order the judge saw them."""
    lines = []
    for v in flagged[:limit]:
        scene, sentence = sentences[v.index]
        what = "nói khác với nguồn" if v.verdict == CONTRADICTS else "nêu điều nguồn không nói"
        why = f" ({v.reason.strip().rstrip('.')})" if v.reason.strip() else ""
        lines.append(f"cảnh {scene}: “{sentence.strip()}” — {what}{why}")
    return (
        "Có câu không đúng với nguồn: "
        + "; ".join(lines)
        + ". Viết lại các câu đó cho đúng ý nguồn, hoặc bỏ hẳn; không thêm nguyên nhân, kết quả, "
        "so sánh hay lời bình mà nguồn không nói."
    )
