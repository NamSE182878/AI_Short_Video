"""Quality checks for an LLM-written script (roadmap 1.2). Model-agnostic, stdlib only.

A check returns a list of Issue. `blocking` issues trigger a rewrite; the rest are shown to the
user as warnings. Thresholds come from the template (`[script]` section) with defaults below.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass, field
from typing import Any

from shortvid.core.contracts import Script, VideoRequest

# Spoken words (space-separated tokens; a Vietnamese token is one syllable) per second.
# vi measured 2026-12-08 on VieNeu v3 Turbo: 125 words -> 32.6 s audio = 3.84 words/s.
WORDS_PER_SECOND = {"vi": 3.8, "en": 2.5}
DEFAULT_WPS = 2.5

DEFAULT_MAX_WORDS_PER_SENTENCE = 20
DEFAULT_LENGTH_TOLERANCE = 0.25  # +-25% of the target length

# Scripts allowed in narration, per target language (Unicode script prefix of the char name).
ALLOWED_SCRIPTS = {"vi": {"LATIN"}, "en": {"LATIN"}}

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?…])\s+")


class ScriptFormatError(ValueError):
    """The model output could not be turned into a Script (bad JSON, no scenes)."""


@dataclass(frozen=True)
class Issue:
    code: str  # foreign_script | too_short | too_long | scene_count | long_sentence | empty_visual
    message: str  # Vietnamese, shown to the user and fed back to the model
    scene: int | None = None
    blocking: bool = True


@dataclass
class CheckReport:
    issues: list[Issue] = field(default_factory=list)
    words: int = 0
    estimated_seconds: float = 0.0
    target_seconds: int = 0

    @property
    def ok(self) -> bool:
        return not any(i.blocking for i in self.issues)

    @property
    def blocking_count(self) -> int:
        return sum(i.blocking for i in self.issues)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "words": self.words,
            "estimated_seconds": self.estimated_seconds,
            "target_seconds": self.target_seconds,
            "issues": [asdict(i) for i in self.issues],
        }


def count_words(text: str) -> int:
    return len(text.split())


def words_per_second(language: str) -> float:
    return WORDS_PER_SECOND.get(language, DEFAULT_WPS)


def foreign_chars(text: str, language: str) -> str:
    """Letters in text whose Unicode script is not allowed for the language (e.g. Cyrillic)."""
    allowed = ALLOWED_SCRIPTS.get(language)
    if allowed is None:
        return ""
    bad = []
    for ch in text:
        if not ch.isalpha():
            continue
        name = unicodedata.name(ch, "")
        if not any(name.startswith(s) for s in allowed) and ch not in bad:
            bad.append(ch)
    return "".join(bad)


def check_script(script: Script, request: VideoRequest, template: dict) -> CheckReport:
    cfg = template.get("script", {})
    lo, hi = template.get("scene_count", [1, 99])
    max_words = int(cfg.get("max_words_per_sentence", DEFAULT_MAX_WORDS_PER_SENTENCE))
    tolerance = float(cfg.get("length_tolerance", DEFAULT_LENGTH_TOLERANCE))
    wps = words_per_second(request.language)

    report = CheckReport(target_seconds=request.target_seconds)
    issues = report.issues

    n = len(script.scenes)
    if not lo <= n <= hi:
        issues.append(
            Issue("scene_count", f"Có {n} cảnh, cần từ {lo} đến {hi} cảnh.", blocking=False)
        )

    for scene in script.scenes:
        bad = foreign_chars(scene.narration, request.language)
        if bad:
            issues.append(
                Issue(
                    "foreign_script",
                    f"Cảnh {scene.index} có chữ không thuộc ngôn ngữ đích ({bad}): "
                    f"“{scene.narration}”. Viết lại câu này.",
                    scene=scene.index,
                )
            )
        if not scene.visual_prompt.strip():
            issues.append(
                Issue("empty_visual", f"Cảnh {scene.index} thiếu mô tả hình.", scene=scene.index)
            )
        for sentence in _SENTENCE_SPLIT.split(scene.narration.strip()):
            if count_words(sentence) > max_words:
                issues.append(
                    Issue(
                        "long_sentence",
                        f"Cảnh {scene.index} có câu dài {count_words(sentence)} từ "
                        f"(tối đa {max_words}).",
                        scene=scene.index,
                        blocking=False,
                    )
                )

    report.words = sum(count_words(s.narration) for s in script.scenes)
    report.estimated_seconds = round(report.words / wps, 1)
    target_words = round(request.target_seconds * wps)
    low, high = 1 - tolerance, 1 + tolerance
    if report.estimated_seconds < request.target_seconds * low:
        per_scene = round(target_words / max(n, 1))
        counts = ", ".join(f"cảnh {s.index}: {count_words(s.narration)}" for s in script.scenes)
        issues.append(
            Issue(
                "too_short",
                f"Lời thoại chỉ {report.words} từ (~{report.estimated_seconds:g} giây), "
                f"cần khoảng {target_words} từ (~{request.target_seconds} giây). Viết dài thêm: "
                f"mỗi cảnh cần khoảng {per_scene} từ (2-3 câu), hiện có {counts}.",
            )
        )
    elif report.estimated_seconds > request.target_seconds * high:
        issues.append(
            Issue(
                "too_long",
                f"Lời thoại {report.words} từ (~{report.estimated_seconds:g} giây), "
                f"cần khoảng {target_words} từ (~{request.target_seconds} giây). Rút gọn lại.",
            )
        )
    return report
