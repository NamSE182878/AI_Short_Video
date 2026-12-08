"""Vietnamese TTS with VieNeu-TTS v3 Turbo on the torch-free ONNX/CPU path.

Install: `uv sync --extra tts-vieneu` (optional group). Weights download on first use from
huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo into <models dir>/huggingface.
Vetting + license: docs/legal/vetting/pnnbao97__VieNeu-TTS-v3.md, registry `vieneu-tts-v3-turbo`.
"""

from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any, ClassVar

from shortvid.core.providers import ProviderInfo, ProviderKind, VoiceInfo
from shortvid.core.registry import register

INSTALL_HINT = "cd backend; uv sync --extra dev --extra api --extra tts-vieneu"
DEFAULT_VOICE = "Ngọc Huyền"


class TTSUnavailableError(RuntimeError):
    """The TTS package or its model is not installed / cannot be loaded."""


def configure_hf_cache(models_dir: Path | None) -> None:
    """Keep Hugging Face downloads inside our models dir (must run before importing vieneu)."""
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    if models_dir is not None:
        os.environ.setdefault("HF_HUB_CACHE", str(models_dir / "huggingface" / "hub"))


def _parse_label(label: str) -> tuple[str, bool]:
    featured = label.startswith("⭐")
    return label.lstrip("⭐").strip(), featured


@register
class VieNeuV3Turbo:
    info: ClassVar[ProviderInfo] = ProviderInfo(
        ProviderKind.TTS, "vieneu-tts-v3-turbo", license_id="vieneu-tts-v3-turbo"
    )
    sample_rate: ClassVar[int] = 48_000

    # One engine per process: loading takes seconds and ~1 GB RAM; inference is not thread-safe.
    _engine: ClassVar[Any] = None
    _lock: ClassVar[threading.Lock] = threading.Lock()

    def __init__(self, models_dir: Path | None = None, threads: int = 0) -> None:
        self.models_dir = models_dir
        self.threads = threads

    def _load(self) -> Any:
        cls = type(self)
        if cls._engine is None:
            configure_hf_cache(self.models_dir)
            try:
                from vieneu import Vieneu
            except ImportError as exc:
                raise TTSUnavailableError(f"chưa cài VieNeu-TTS. Chạy: {INSTALL_HINT}") from exc
            try:
                # backend="onnx": never imports torch, never runs code from model repos.
                cls._engine = Vieneu(mode="v3turbo", backend="onnx", threads=self.threads)
            except Exception as exc:  # noqa: BLE001 - network/model errors from the SDK
                raise TTSUnavailableError(f"không nạp được model VieNeu: {exc}") from exc
        return cls._engine

    def list_voices(self) -> list[VoiceInfo]:
        with self._lock:
            engine = self._load()
            voices = engine.list_preset_voices()
        out = []
        for label, voice_id in voices:
            text, featured = _parse_label(label)
            out.append(VoiceInfo(id=voice_id, label=text, language="vi", featured=featured))
        return out

    def synthesize(
        self, text: str, language: str, out_path: Path, voice: str | None = None
    ) -> float:
        if not text.strip():
            raise ValueError("text must not be empty")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            engine = self._load()
            audio = engine.infer(text, voice=voice or DEFAULT_VOICE)
            engine.save(audio, str(out_path))
        import soundfile  # dependency of vieneu; reads the trimmed file actually written

        return round(float(soundfile.info(str(out_path)).duration), 3)
