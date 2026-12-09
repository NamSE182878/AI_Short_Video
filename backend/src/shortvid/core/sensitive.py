"""Sensitive topics (roadmap S.2): history, politics, religion. Stdlib only.

The owner's rule (context/content-safety.md): these topics are written only from reliable,
clear sources. Until source-grounded writing exists (S.3), an idea that touches one is refused
before any model call, and a script that drifts into one is sent back for a rewrite.

The term lists live in `configs/safety/sensitive_topics.toml`, attached to every loaded
template as `template["sensitive"]` (see core.config.load_template).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# "năm 938", "thế kỷ 15", "thế kỉ X", "40 TCN", "40 trước Công nguyên"
_YEAR = re.compile(r"\bnăm\s+(\d{3,4})\b")  # 3+ digits: "sinh viên năm 3" is not a year
_CENTURY = re.compile(r"\bthế k[ỷỉ]\s+(\d{1,2}|[ivxlc]+)\b")
_BCE = re.compile(r"\b\d{1,4}\s*(?:tcn|trước công nguyên)\b")
_ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}


@dataclass(frozen=True)
class Topic:
    key: str
    label: str  # Vietnamese, shown to the user
    pattern: re.Pattern[str]


@dataclass(frozen=True)
class Policy:
    topics: tuple[Topic, ...] = ()
    max_history_year: int = 0  # 0 = years are not a signal


@dataclass(frozen=True)
class Hit:
    key: str
    label: str
    terms: tuple[str, ...]  # what matched, as written in the text (lowercased)


class SensitiveTopicError(ValueError):
    """The idea (or the script written for it) touches a sensitive topic without a source."""

    def __init__(self, message: str, hits: list[Hit], attempts: list | None = None):
        super().__init__(message)
        self.hits = hits
        self.attempts = attempts  # the writing attempts that led here, saved with the job


def _fold(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def load_policy(data: dict | None) -> Policy:
    """Policy from the parsed `sensitive_topics.toml`. None or {} = no checks.
    Raises ValueError (naming the topic) for a bad regex or a missing field."""
    if not data:
        return Policy()
    topics = []
    for raw in data.get("topics", []):
        key = raw.get("key")
        terms = raw.get("terms") or []
        if not key or not raw.get("label") or not terms:
            raise ValueError(f"sensitive topic needs key, label and terms: {raw!r}")
        try:
            pattern = re.compile(r"\b(?:" + "|".join(_fold(t) for t in terms) + r")\b")
        except re.error as exc:
            raise ValueError(f"sensitive topic {key}: bad regex in terms: {exc}") from exc
        topics.append(Topic(key, raw["label"], pattern))
    return Policy(tuple(topics), int(data.get("max_history_year", 0)))


def _century_start(token: str) -> int | None:
    """First year of "thế kỷ 15" / "thế kỷ XV" (= 1400)."""
    if token.isdigit():
        number = int(token)
    else:
        number, prev = 0, 0
        for ch in reversed(token):
            value = _ROMAN.get(ch)
            if value is None:
                return None
            number += -value if value < prev else value
            prev = max(prev, value)
    return (number - 1) * 100 if number else None


def _old_dates(folded: str, max_year: int) -> list[str]:
    found = [m.group(0) for m in _YEAR.finditer(folded) if int(m.group(1)) <= max_year]
    for m in _CENTURY.finditer(folded):
        start = _century_start(m.group(1))
        if start is not None and start <= max_year:
            found.append(m.group(0))
    found += [m.group(0) for m in _BCE.finditer(folded)]
    return found


def find_sensitive(text: str, policy: Policy) -> list[Hit]:
    """Topics the text touches, in policy order, each with the distinct terms found."""
    folded = _fold(text)
    hits = []
    for topic in policy.topics:
        found = dict.fromkeys(m.group(0) for m in topic.pattern.finditer(folded))
        if topic.key == "history" and policy.max_history_year:
            found.update(dict.fromkeys(_old_dates(folded, policy.max_history_year)))
        if found:
            hits.append(Hit(topic.key, topic.label, tuple(found)))
    return hits


def only_unsourced(hits: list[Hit], source: str) -> list[Hit]:
    """S.3: drop the terms the user's source itself contains; topics left with none go away."""
    folded = " ".join(_fold(source).split())
    kept = []
    for hit in hits:
        terms = tuple(t for t in hit.terms if " ".join(t.split()) not in folded)
        if terms:
            kept.append(Hit(hit.key, hit.label, terms))
    return kept


def _quoted(hits: list[Hit], limit: int = 4) -> str:
    terms = [t for h in hits for t in h.terms][:limit]
    return ", ".join(f"“{t}”" for t in terms)


def refusal_message(hits: list[Hit]) -> str:
    """Why an idea is refused and what the user can do instead (Vietnamese, plain words)."""
    labels = " / ".join(dict.fromkeys(h.label for h in hits))
    return (
        f"Ý tưởng này thuộc chủ đề {labels} (có {_quoted(hits)}). Với chủ đề nhạy cảm, app chỉ "
        "viết khi có nguồn tin cậy, vì AI dễ viết sai sự thật (sai tên người, năm, sự kiện) — "
        "đăng lên có thể bị xử phạt hoặc kiện. Bạn có thể: đổi sang một ý tưởng đời thường "
        "(mẹo vặt, khoa học, ẩm thực, sức khỏe…), hoặc dán đoạn văn từ nguồn tin cậy (sách "
        "giáo khoa, báo chính thống…) vào ô “Nguồn tham khảo” (dòng lệnh: --source-file) để "
        "app chỉ viết theo đúng tài liệu đó."
    )


def claim_fix(hits: list[Hit]) -> str:
    """Rewrite instruction for a script that drifted into a sensitive topic."""
    labels = " / ".join(dict.fromkeys(h.label for h in hits))
    return (
        f"Kịch bản có chi tiết {labels} chưa có nguồn kiểm chứng: {_quoted(hits, 6)}. Bỏ hẳn "
        "các chi tiết này (tên nhân vật, triều đại, năm, sự kiện, truyền thuyết); chỉ nói điều "
        "đời thường mà ai cũng tự kiểm chứng được."
    )


def drift_message(hits: list[Hit], attempts: int) -> str:
    """Why a script was stopped after the rewrites still kept sensitive details."""
    labels = " / ".join(dict.fromkeys(h.label for h in hits))
    return (
        f"Sau {attempts} lần viết, kịch bản vẫn nhắc tới chi tiết {labels} ({_quoted(hits)}) "
        "mà app không kiểm chứng được, nên dừng lại để tránh sai sự thật. Hãy đổi ý tưởng "
        "theo hướng đời thường hơn rồi thử lại."
    )
