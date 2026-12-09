"""Data contracts passed between pipeline stages."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class VideoRequest:
    """What the user asks for. The only required input is the idea."""

    idea: str
    template: str = "default"
    language: str = "vi"
    aspect_ratio: str = "9:16"
    target_seconds: int = 45
    # S.3: text pasted from a reliable source; the script may only use its names and numbers
    source: str = ""

    def __post_init__(self) -> None:
        if not self.idea.strip():
            raise ValueError("idea must not be empty")
        if self.target_seconds <= 0:
            raise ValueError("target_seconds must be positive")


@dataclass
class Scene:
    index: int
    narration: str
    visual_prompt: str
    duration_s: float | None = None
    audio_path: Path | None = None
    visual_path: Path | None = None


@dataclass
class Script:
    title: str
    scenes: list[Scene]

    @property
    def total_duration_s(self) -> float | None:
        if any(s.duration_s is None for s in self.scenes):
            return None
        return round(sum(s.duration_s or 0.0 for s in self.scenes), 3)


@dataclass(frozen=True)
class SubtitleCue:
    start_s: float
    end_s: float
    text: str


@dataclass(frozen=True)
class WordTiming:
    """One spoken word (a Vietnamese syllable) and when it is heard, in seconds."""

    text: str
    start_s: float
    end_s: float


@dataclass
class JobContext:
    """Mutable state of one video job. Stages read and write it in order."""

    job_id: str
    request: VideoRequest
    workdir: Path
    script: Script | None = None
    subtitles: list[SubtitleCue] = field(default_factory=list)
    music_path: Path | None = None
    output_path: Path | None = None
    completed_stages: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
