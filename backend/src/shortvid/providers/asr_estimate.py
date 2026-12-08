"""Fallback aligner without any model: spreads the script's words over the audio by length.

Used when Whisper is not installed (lite machines, CI) or on request. Less precise (a line may
drift by a few tenths of a second) but needs no download.
"""

from __future__ import annotations

from pathlib import Path
from typing import ClassVar

from shortvid.core import subtitles
from shortvid.core.contracts import WordTiming
from shortvid.core.providers import ProviderInfo, ProviderKind
from shortvid.core.registry import register


@register
class EstimateAligner:
    info: ClassVar[ProviderInfo] = ProviderInfo(
        ProviderKind.ASR, "align-estimate", license_id="shortvid-builtin"
    )

    def __init__(self, models_dir: Path | None = None) -> None:
        self.models_dir = models_dir

    def align(self, audio_path: Path, text: str, language: str) -> list[WordTiming]:
        return subtitles.estimate_words(text, subtitles.wav_duration(audio_path))
