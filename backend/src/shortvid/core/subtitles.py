"""Subtitle timing (roadmap 1.4): align script words to ASR timings, group cues, write SRT.

Stdlib only. The text shown is always the script's own words; ASR only supplies timings.
"""

from __future__ import annotations

import difflib
import unicodedata
import wave
from collections.abc import Sequence
from pathlib import Path

from shortvid.core.contracts import SubtitleCue, WordTiming

SENTENCE_END = (".", "!", "?", "…", ":", ";")
CLAUSE_END = (",",)
DEFAULT_MAX_CHARS = 32


def normalize(word: str) -> str:
    """Lowercase, NFC, no punctuation — for matching script words to ASR words."""
    word = unicodedata.normalize("NFC", word).lower()
    return "".join(ch for ch in word if ch.isalnum())


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def _weight(word: str) -> float:
    """Relative speaking time of a word: letters + a pause after punctuation."""
    base = max(len(normalize(word)), 1) + 2.0
    if word.endswith(SENTENCE_END):
        base += 4.0
    elif word.endswith(CLAUSE_END):
        base += 2.0
    return base


def _spread(words: Sequence[str], start: float, end: float) -> list[WordTiming]:
    """Place words between start and end proportionally to their weight."""
    if not words:
        return []
    end = max(end, start)
    weights = [_weight(w) for w in words]
    total = sum(weights)
    out, t = [], start
    for word, weight in zip(words, weights, strict=True):
        span = (end - start) * weight / total
        out.append(WordTiming(word, round(t, 3), round(t + span, 3)))
        t += span
    return out


def estimate_words(text: str, duration_s: float, lead_s: float = 0.05) -> list[WordTiming]:
    """No ASR: spread the script's words over the audio by length (fallback method)."""
    words = text.split()
    tail = min(0.15, duration_s * 0.05)
    return _spread(words, min(lead_s, duration_s), max(duration_s - tail, 0.0))


def align_words(text: str, asr: Sequence[WordTiming], duration_s: float) -> list[WordTiming]:
    """Give every script word a time, using ASR words where they match.

    Matched words copy the ASR timing. Runs of unmatched script words are spread over the
    gap between their matched neighbours. Result is monotonic and within [0, duration].
    """
    words = text.split()
    if not words:
        return []
    if not asr:
        return estimate_words(text, duration_s)

    a = [normalize(w) for w in words]
    b = [normalize(w.text) for w in asr]
    timed: list[WordTiming | None] = [None] * len(words)
    matcher = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    for block in matcher.get_matching_blocks():
        for k in range(block.size):
            src = asr[block.b + k]
            timed[block.a + k] = WordTiming(words[block.a + k], src.start_s, src.end_s)

    # Fill gaps of unmatched words between known neighbours.
    i = 0
    while i < len(words):
        if timed[i] is not None:
            i += 1
            continue
        j = i
        while j < len(words) and timed[j] is None:
            j += 1
        prev_end = timed[i - 1].end_s if i > 0 and timed[i - 1] else 0.0
        next_start = timed[j].start_s if j < len(words) and timed[j] else duration_s
        for k, wt in enumerate(_spread(words[i:j], prev_end, next_start)):
            timed[i + k] = wt
        i = j

    # Clamp and make monotonic.
    out: list[WordTiming] = []
    last = 0.0
    for wt in timed:
        assert wt is not None
        start = min(max(wt.start_s, last), duration_s)
        end = min(max(wt.end_s, start), duration_s)
        out.append(WordTiming(wt.text, round(start, 3), round(end, 3)))
        last = start
    return out


def group_cues(
    words: Sequence[WordTiming],
    words_per_cue: int = 3,
    max_chars: int = DEFAULT_MAX_CHARS,
) -> list[SubtitleCue]:
    """Short on-screen lines: at most words_per_cue words / max_chars characters, and a line
    always ends at the end of a sentence. A sentence's last word is never left alone on a
    line: it joins the previous line (one word over the limit) instead."""
    cues: list[SubtitleCue] = []
    line: list[WordTiming] = []

    def flush() -> None:
        if line:
            text = " ".join(w.text for w in line)
            cues.append(SubtitleCue(line[0].start_s, line[-1].end_s, text))
            line.clear()

    for w in words:
        candidate = " ".join([*(x.text for x in line), w.text])
        full = len(line) >= words_per_cue or len(candidate) > max_chars
        orphan = w.text.endswith(SENTENCE_END) and len(candidate) <= max_chars + 8
        if line and full and not orphan:
            flush()
        line.append(w)
        if w.text.endswith(SENTENCE_END):
            flush()
    flush()
    return cues


def shift(words: Sequence[WordTiming], offset_s: float) -> list[WordTiming]:
    return [
        WordTiming(w.text, round(w.start_s + offset_s, 3), round(w.end_s + offset_s, 3))
        for w in words
    ]


def _srt_time(seconds: float) -> str:
    ms = max(int(round(seconds * 1000)), 0)
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def to_srt(cues: Sequence[SubtitleCue]) -> str:
    blocks = [
        f"{i}\n{_srt_time(c.start_s)} --> {_srt_time(c.end_s)}\n{c.text}\n"
        for i, c in enumerate(cues, start=1)
    ]
    return "\n".join(blocks)
