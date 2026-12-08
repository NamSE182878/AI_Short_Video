"""Word timings with faster-whisper (CTranslate2), CPU int8 by default.

Install: `uv sync --extra asr-whisper` (optional group). Weights download on first use into
<models dir>/huggingface. Vetting: docs/legal/vetting/SYSTRAN__faster-whisper-2026-12-08.md.

Audio is decoded here (soundfile + soxr) and passed as a numpy array, so faster-whisper never
uses PyAV/FFmpeg to read files (av 19 is incompatible with faster-whisper 1.2.1, and keeping
FFmpeg out of the runtime path simplifies packaging — see registry `pyav-ffmpeg`).
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, ClassVar

from shortvid.core import subtitles
from shortvid.core.contracts import WordTiming
from shortvid.core.providers import ProviderInfo, ProviderKind
from shortvid.core.registry import register
from shortvid.providers.hf_cache import configure_hf_cache

INSTALL_HINT = "cd backend; uv sync --extra dev --extra api --extra tts-vieneu --extra asr-whisper"
WHISPER_RATE = 16_000


class ASRUnavailableError(RuntimeError):
    """faster-whisper or its model is not installed / cannot be loaded."""


def load_audio_16k(path: Path) -> Any:
    import numpy as np
    import soundfile
    import soxr

    audio, rate = soundfile.read(str(path), dtype="float32", always_2d=True)
    mono = audio.mean(axis=1)
    if rate != WHISPER_RATE:
        mono = soxr.resample(mono, rate, WHISPER_RATE)
    return mono.astype(np.float32)


class WhisperAligner:
    """Generic faster-whisper aligner; subclasses pin the model repo per license id."""

    info: ClassVar[ProviderInfo]
    repo: ClassVar[str]
    _models: ClassVar[dict[str, Any]] = {}
    _lock: ClassVar[threading.Lock] = threading.Lock()

    def __init__(
        self, models_dir: Path | None = None, device: str = "cpu", compute_type: str = "int8"
    ) -> None:
        self.models_dir = models_dir
        self.device = device
        self.compute_type = compute_type

    def _model(self) -> Any:
        key = f"{self.repo}|{self.device}|{self.compute_type}"
        if key not in self._models:
            configure_hf_cache(self.models_dir)
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise ASRUnavailableError(f"chưa cài faster-whisper. Chạy: {INSTALL_HINT}") from exc
            try:
                self._models[key] = WhisperModel(
                    self.repo, device=self.device, compute_type=self.compute_type
                )
            except Exception as exc:  # noqa: BLE001 - download/model errors
                raise ASRUnavailableError(f"không nạp được model Whisper: {exc}") from exc
        return self._models[key]

    def transcribe_words(self, audio_path: Path, language: str, hint: str = "") -> list[WordTiming]:
        """Raw ASR words with timings (what Whisper heard)."""
        with self._lock:
            model = self._model()
            try:
                audio = load_audio_16k(audio_path)
            except ImportError as exc:
                raise ASRUnavailableError(f"thiếu soundfile/soxr. Chạy: {INSTALL_HINT}") from exc
            segments, _ = model.transcribe(
                audio,
                language=language,
                word_timestamps=True,
                initial_prompt=hint or None,
                beam_size=1,
                vad_filter=False,
                condition_on_previous_text=False,
            )
            return [
                WordTiming(w.word.strip(), float(w.start), float(w.end))
                for seg in segments
                for w in (seg.words or [])
                if w.word.strip()
            ]

    def align(self, audio_path: Path, text: str, language: str) -> list[WordTiming]:
        heard = self.transcribe_words(audio_path, language, hint=text)
        return subtitles.align_words(text, heard, subtitles.wav_duration(audio_path))


@register
class FasterWhisperSmall(WhisperAligner):
    info = ProviderInfo(ProviderKind.ASR, "faster-whisper-small", license_id="faster-whisper-small")
    repo = "Systran/faster-whisper-small"


@register
class FasterWhisperLargeV3Turbo(WhisperAligner):
    info = ProviderInfo(
        ProviderKind.ASR,
        "faster-whisper-large-v3-turbo",
        license_id="faster-whisper-large-v3-turbo",
        min_vram_gb=0,
    )
    repo = "deepdml/faster-whisper-large-v3-turbo-ct2"
