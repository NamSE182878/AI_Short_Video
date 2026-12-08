"""Provider interfaces. Every model or service is an adapter implementing one of these."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import ClassVar, Protocol, runtime_checkable

from shortvid.core.contracts import Scene, Script, SubtitleCue, VideoRequest


class ProviderKind(StrEnum):
    LLM = "llm"
    TTS = "tts"
    IMAGE = "image"
    VIDEO = "video"
    ASR = "asr"
    MUSIC = "music"
    COMPOSER = "composer"


@dataclass(frozen=True)
class ProviderInfo:
    """Static description of a provider adapter.

    license_id must match a component id in registry/licenses.toml.
    """

    kind: ProviderKind
    id: str
    license_id: str
    min_vram_gb: float = 0.0
    local: bool = True


@runtime_checkable
class Provider(Protocol):
    info: ClassVar[ProviderInfo]


class ScriptWriter(Provider, Protocol):
    def write_script(self, request: VideoRequest, template: dict) -> Script:
        """Raise core.script_check.ScriptFormatError if the output cannot be parsed."""
        ...

    def revise_script(
        self, request: VideoRequest, template: dict, script: Script, problems: list[str]
    ) -> Script:
        """Return a corrected script that fixes the listed problems (Vietnamese messages)."""
        ...


class SpeechSynthesizer(Provider, Protocol):
    def synthesize(self, text: str, language: str, out_path: Path) -> float:
        """Write audio to out_path and return its duration in seconds."""
        ...


class ImageGenerator(Provider, Protocol):
    def generate(self, scene: Scene, width: int, height: int, out_path: Path) -> Path: ...


class VideoGenerator(Provider, Protocol):
    def generate(self, scene: Scene, width: int, height: int, out_path: Path) -> Path: ...


class Transcriber(Provider, Protocol):
    def align(self, audio_path: Path, text: str, language: str) -> list[SubtitleCue]: ...


class MusicSource(Provider, Protocol):
    def pick(self, mood: str, min_duration_s: float, out_dir: Path) -> Path: ...


class Composer(Provider, Protocol):
    def compose(
        self,
        script: Script,
        subtitles: list[SubtitleCue],
        music_path: Path | None,
        out_path: Path,
    ) -> Path: ...
