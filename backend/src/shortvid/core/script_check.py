"""Quality checks for an LLM-written script (roadmap 1.2). Model-agnostic, stdlib only.

A check returns a list of Issue. `blocking` issues trigger a rewrite; the rest are shown to the
user as warnings. Thresholds come from the template (`[script]` section) with defaults below.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass, field, replace
from typing import Any

from shortvid.core import grounding, sensitive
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
    code: str  # foreign_script | too_short | too_long | scene_count | long_sentence |
    # empty_visual | banned_phrase | repeated_sentence | ai_tell | same_opening |
    # sensitive_claim (S.2: history/politics/religion details without a source) |
    # unsourced_detail (S.3: a number or name that is not in the user's source)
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


WORDS_PER_SENTENCE_GOAL = 12  # short spoken sentences, well under max_words_per_sentence


@dataclass(frozen=True)
class SectionPlan:
    name: str
    first: int  # 1-based scene numbers
    last: int
    guide: str = ""


@dataclass(frozen=True)
class ScenePlan:
    scenes: int
    words: int  # spoken words for the whole script
    words_per_scene: int
    sentences_per_scene: int | None
    sections: list[SectionPlan]


def scene_plan(template: dict, target_seconds: int, language: str = "vi") -> ScenePlan:
    """How many scenes, how long each, and which scenes belong to which template section
    (`[[script.sections]]` with `share` of the narration), for the target length (roadmap Q.2).
    A fixed plan is much easier for a small model to follow than "about N words"."""
    cfg = template.get("script", {})
    lo, hi = template.get("scene_count", [1, 99])
    words = round(target_seconds * words_per_second(language))
    sentences = int(cfg.get("sentences_per_scene", 0)) or None
    per_scene_goal = (sentences or 2) * WORDS_PER_SENTENCE_GOAL
    sections = [s for s in cfg.get("sections", []) if float(s.get("share", 0)) > 0]
    n = max(lo, min(hi, round(words / per_scene_goal)))
    if sections:
        n = max(n, min(hi, len(sections)))
    plans: list[SectionPlan] = []
    if sections and n >= len(sections):
        total = sum(float(s["share"]) for s in sections)
        exact = [float(s["share"]) / total * n for s in sections]
        counts = [max(1, int(x)) for x in exact]
        while sum(counts) < n:  # largest remainder gets the next scene
            i = max(range(len(counts)), key=lambda k: exact[k] - counts[k])
            counts[i] += 1
        while sum(counts) > n:  # take back from the biggest section
            i = max(range(len(counts)), key=lambda k: (counts[k] - exact[k], counts[k]))
            if counts[i] <= 1:
                i = max(range(len(counts)), key=lambda k: counts[k])
            counts[i] -= 1
        first = 1
        for section, count in zip(sections, counts, strict=True):
            plans.append(
                SectionPlan(
                    str(section.get("name", "")), first, first + count - 1, section.get("guide", "")
                )
            )
            first += count
    return ScenePlan(n, words, round(words / n), sentences, plans)


def split_sentences(text: str) -> list[str]:
    """Spoken sentences of a narration (split after . ! ? …)."""
    return [s for s in _SENTENCE_SPLIT.split(text.strip()) if s.strip()]


def script_sentences(script: Script) -> list[tuple[int, str]]:
    """(scene index, sentence) for every spoken sentence, in reading order."""
    return [(s.index, x.strip()) for s in script.scenes for x in split_sentences(s.narration)]


def drop_sentences(script: Script, drop: set[tuple[int, str]]) -> Script:
    """A copy of `script` without the given (scene index, sentence) pairs; scenes left empty are
    removed and the rest renumbered (S.5: cutting a wrong sentence is always safe)."""
    scenes = []
    for scene in script.scenes:
        kept = [x.strip() for x in split_sentences(scene.narration)]
        kept = [x for x in kept if (scene.index, x) not in drop]
        if kept:
            scenes.append(replace(scene, index=len(scenes) + 1, narration=" ".join(kept)))
    return Script(title=script.title, scenes=scenes)


def move_sentences(
    script: Script,
    moves: list[tuple[tuple[int, str], tuple[int, str] | None, tuple[int, str] | None]],
) -> Script:
    """S.7: a copy of `script` with each (sentence, goes_after, goes_before) moved — right after
    `goes_after`, else right before `goes_before` — into that sentence's scene. Moves whose
    target is missing are skipped; scenes left empty are removed and the rest renumbered."""
    flat = [
        [scene.index, x.strip()]
        for scene in script.scenes
        for x in split_sentences(scene.narration)
    ]
    for item, after, before in moves:
        target = after or before
        if target is None or list(item) not in flat or list(target) not in flat:
            continue
        flat.remove(list(item))
        at = flat.index(list(target)) + (1 if after else 0)
        flat.insert(at, [target[0], item[1]])
    scenes = []
    for scene in script.scenes:
        kept = [text for index, text in flat if index == scene.index]
        if kept:
            scenes.append(replace(scene, index=len(scenes) + 1, narration=" ".join(kept)))
    return Script(title=script.title, scenes=scenes)


def _fold(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def banned_phrases(text: str, phrases: list[str]) -> list[str]:
    """Template-banned clichés (`[script] banned_phrases`) found in text, ignoring case and
    extra spaces; a phrase matches whole words only ("tuyệt vời" not inside a longer word)."""
    folded = f" {_fold(re.sub(r'[^\w\s]', ' ', text))} "
    return [p for p in phrases if p.strip() and f" {_fold(p)} " in folded]


@dataclass(frozen=True)
class AiTell:
    """A Vietnamese "sounds like AI" pattern from `[[script.ai_tells]]` (roadmap Q.2b).

    `pattern` is a regex matched case-insensitively on the whole narration. The script may use
    it at most `max` times (0 = never); more than that is an issue, blocking unless
    `blocking = false`. `fix` tells the model how to say it naturally."""

    name: str
    pattern: re.Pattern[str]
    max: int = 0
    blocking: bool = True
    fix: str = ""


def load_ai_tells(template: dict) -> list[AiTell]:
    """Parse `[[script.ai_tells]]`; a bad regex raises ValueError naming the tell."""
    tells = []
    for raw in template.get("script", {}).get("ai_tells", []):
        name = str(raw.get("name", "")).strip()
        try:
            pattern = re.compile(str(raw["pattern"]), re.IGNORECASE)
        except (KeyError, re.error) as error:
            raise ValueError(f"ai_tells '{name}': bad pattern ({error})") from error
        tells.append(
            AiTell(
                name,
                pattern,
                int(raw.get("max", 0)),
                bool(raw.get("blocking", True)),
                str(raw.get("fix", "")),
            )
        )
    return tells


def find_ai_tells(text: str, tells: list[AiTell]) -> list[tuple[AiTell, list[str]]]:
    """Tells used more often than allowed in text, with the matched snippets."""
    folded = " ".join(unicodedata.normalize("NFC", text).split())
    found = []
    for tell in tells:
        hits = [m.group(0) for m in tell.pattern.finditer(folded)]
        if len(hits) > tell.max:
            found.append((tell, hits))
    return found


def repeated_openings(sentences: list[str], words: int = 2) -> dict[str, int]:
    """How many sentences start with each opening of `words` words ("Lãi suất kép ...")."""
    counts: dict[str, int] = {}
    for sentence in sentences:
        head = _fold(re.sub(r"[^\w\s]", " ", sentence)).split()[:words]
        if len(head) == words:
            key = " ".join(head)
            counts[key] = counts.get(key, 0) + 1
    return counts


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
        for sentence in split_sentences(scene.narration):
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

        for phrase in banned_phrases(scene.narration, cfg.get("banned_phrases", [])):
            issues.append(
                Issue(
                    "banned_phrase",
                    f"Cảnh {scene.index} dùng cụm sáo rỗng “{phrase}”: viết lại câu đó bằng "
                    "một chi tiết cụ thể (con số, địa danh, hành động, ví dụ).",
                    scene=scene.index,
                )
            )

    seen: dict[str, int] = {}
    for scene in script.scenes if cfg.get("forbid_repeats") else []:
        for sentence in split_sentences(scene.narration):
            key = _fold(re.sub(r"[^\w\s]", " ", sentence))
            if count_words(key) < 4:  # short interjections may repeat ("Vậy thôi.")
                continue
            if key in seen:
                issues.append(
                    Issue(
                        "repeated_sentence",
                        f"Cảnh {scene.index} lặp lại nguyên câu của cảnh {seen[key]}: "
                        f"“{sentence.strip()}”. Thay bằng một ý mới.",
                        scene=scene.index,
                    )
                )
            else:
                seen[key] = scene.index

    whole = " ".join(s.narration for s in script.scenes)
    max_same = int(cfg.get("max_same_opening", 0))  # 0 = not checked
    if max_same:
        for opening, count in repeated_openings(split_sentences(whole)).items():
            if count > max_same:
                issues.append(
                    Issue(
                        "same_opening",
                        f"{count} câu cùng mở đầu bằng “{opening} …” (tối đa {max_same}). "
                        "Mở đầu mỗi câu một kiểu: bằng thời điểm, nơi chốn, hành động hay "
                        "con người đúng với nội dung câu đó, hoặc gộp hai câu làm một.",
                    )
                )
    claims = sensitive.find_sensitive(
        f"{script.title}\n{whole}", sensitive.load_policy(template.get("sensitive"))
    )
    if request.source:  # S.3: a sensitive term the source itself uses is fine
        claims = sensitive.only_unsourced(claims, request.source)
    if claims:
        issues.append(Issue("sensitive_claim", sensitive.claim_fix(claims)))
    if request.source:
        missing = grounding.unsupported_details(
            f"{script.title}\n{whole}",
            request.source,
            (template.get("grounding") or {}).get("always_allowed", []),
        )
        if missing:
            issues.append(Issue("unsourced_detail", grounding.fix_message(missing)))
        swapped = grounding.out_of_order(script_sentences(script), request.source)
        if swapped:  # S.7: events told in another order than the source tells them
            issues.append(Issue("out_of_order", grounding.order_message(swapped)))
    for tell, hits in find_ai_tells(whole, load_ai_tells(template)):
        allowed = "không được dùng" if tell.max == 0 else f"tối đa {tell.max} lần"
        sample = ", ".join(f"“{h.strip()}”" for h in hits[:3])
        issues.append(
            Issue(
                "ai_tell",
                f"Giọng AI — {tell.name} ({allowed}, đang có {len(hits)}): {sample}. "
                + (tell.fix or "Viết lại tự nhiên như người nói chuyện."),
                blocking=tell.blocking,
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
                # S.3: with a source, shorter beats padding it with invented details
                blocking=not request.source,
            )
        )
        if request.source:  # S.6: short and the source still has ideas left → tell them
            missing = grounding.uncovered_ideas(f"{script.title}\n{whole}", request.source)
            if missing:
                issues.append(Issue("missing_ideas", grounding.coverage_message(missing)))
    elif report.estimated_seconds > request.target_seconds * high:
        issues.append(
            Issue(
                "too_long",
                f"Lời thoại {report.words} từ (~{report.estimated_seconds:g} giây), "
                f"cần khoảng {target_words} từ (~{request.target_seconds} giây). Rút gọn lại.",
            )
        )
    return report
