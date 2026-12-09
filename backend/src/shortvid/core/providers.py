"""Provider interfaces. Every model or service is an adapter implementing one of these."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import ClassVar, Protocol, runtime_checkable

from shortvid.core.composition import MusicMix, RenderSettings, Shot
from shortvid.core.contracts import Scene, Script, VideoRequest, WordTiming
from shortvid.core.grounding import SentenceVerdict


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


@runtime_checkable
class SourceChecker(Protocol):
    """Optional extra a ScriptWriter may offer (roadmap S.5): judge each script sentence
    against a source text. Returns verdicts by 0-based sentence index; a sentence without a
    verdict counts as not flagged."""

    def check_against_source(self, sentences: list[str], source: str) -> list[SentenceVerdict]: ...


@dataclass(frozen=True)
class VoiceInfo:
    """A selectable voice of a TTS provider."""

    id: str  # passed back to synthesize(voice=...)
    label: str  # human-readable, may contain gender/region/style
    language: str = "vi"
    featured: bool = False


class SpeechSynthesizer(Provider, Protocol):
    def list_voices(self) -> list[VoiceInfo]: ...

    def synthesize(
        self, text: str, language: str, out_path: Path, voice: str | None = None
    ) -> float:
        """Write a WAV file to out_path and return its duration in seconds.

        voice=None uses the provider's default voice.
        """
        ...


class ImageUnavailableError(RuntimeError):
    """The image backend (e.g. the ComfyUI server or its model) is not available."""


class ImageGenerator(Provider, Protocol):
    megapixels: float  # native resolution of the model (SDXL/FLUX ~1.0)

    def check(self) -> None:
        """Raise ImageUnavailableError (Vietnamese message + how to fix) if it cannot run."""
        ...

    def generate(
        self,
        prompt: str,
        out_path: Path,
        width: int,
        height: int,
        negative: str = "",
        seed: int = 0,
    ) -> Path:
        """Write a PNG image to out_path and return it."""
        ...


class VideoGenerator(Provider, Protocol):
    def generate(self, scene: Scene, width: int, height: int, out_path: Path) -> Path: ...


class Transcriber(Provider, Protocol):
    def align(self, audio_path: Path, text: str, language: str) -> list[WordTiming]:
        """Return one WordTiming per whitespace-separated word of `text`, in order, with times
        relative to the start of audio_path. The words are the script's, not what ASR heard."""
        ...


class MusicUnavailableError(RuntimeError):
    """The music source (e.g. FFmpeg for synthesised music) is not available."""


class MusicSource(Provider, Protocol):
    def moods(self) -> list[tuple[str, str]]:
        """(id, Vietnamese label) of the moods this source can deliver."""
        ...

    def check(self) -> None:
        """Raise MusicUnavailableError (Vietnamese message + how to fix) if it cannot run."""
        ...

    def pick(self, mood: str, min_duration_s: float, out_path: Path) -> Path:
        """Write a background track of at least min_duration_s (WAV, faded out at the end) for
        the mood to out_path and return it. Unknown moods fall back to the source's default."""
        ...


class ComposerUnavailableError(RuntimeError):
    """The video tool (e.g. FFmpeg) is missing or lacks a needed feature."""


class Composer(Provider, Protocol):
    def check(self) -> None:
        """Raise ComposerUnavailableError (Vietnamese message + how to fix) if it cannot run."""
        ...

    def compose(
        self,
        shots: list[Shot],
        audio_path: Path,
        out_path: Path,
        settings: RenderSettings,
        subtitles_ass: Path | None = None,
        fonts_dir: Path | None = None,
        music: MusicMix | None = None,
    ) -> Path:
        """Render the shots on the audio timeline (Ken Burns, cross-fades, colour grade,
        burned-in ASS subtitles, optional background music ducked under the voice) to an MP4
        at out_path."""
        ...
