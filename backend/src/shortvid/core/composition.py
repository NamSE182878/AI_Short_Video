"""Video composition plan (roadmap 1.6): shots on the audio timeline, motion, render settings.

Stdlib only. The composer provider turns this plan into an FFmpeg command.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

# Slow Ken Burns moves, cycled so consecutive scenes change direction.
MOTIONS = ("zoom_in", "pan_right", "zoom_out", "pan_left")
ZOOM = 0.12  # max extra zoom (12%)


@dataclass(frozen=True)
class RenderSettings:
    name: str
    width: int
    height: int
    fps: int = 30
    crf: int = 20
    preset: str = "medium"
    transition_s: float = 0.4
    contrast: float = 1.05
    saturation: float = 1.10
    supersample: int = 2  # Ken Burns works on a 2x image so the motion is not jerky


QUALITIES = {
    "preview": RenderSettings("preview", 720, 1280, crf=26, preset="veryfast"),
    "final": RenderSettings("final", 1080, 1920, crf=20, preset="medium"),
}


@dataclass(frozen=True)
class MusicMix:
    """Background music under the narration. The music ducks (gets quieter) while the voice
    speaks: a sidechain compressor keyed by the voice."""

    path: Path
    volume_db: float = -4.0  # gain on the track (synth music is ~-23 dB RMS) before ducking
    duck_threshold: float = 0.03  # voice level (0..1) above which the music ducks
    duck_ratio: float = 8.0
    attack_ms: float = 20.0
    release_ms: float = 500.0
    fade_in_s: float = 1.0
    fade_out_s: float = 2.0


@dataclass(frozen=True)
class Shot:
    index: int
    image: Path
    start_s: float  # on the audio timeline
    duration_s: float
    motion: str

    @property
    def end_s(self) -> float:
        return round(self.start_s + self.duration_s, 3)


def settings(quality: str) -> RenderSettings:
    try:
        return QUALITIES[quality]
    except KeyError as exc:
        raise ValueError(f"chất lượng không hợp lệ: {quality!r} (preview | final)") from exc


def motion_for(position: int) -> str:
    return MOTIONS[position % len(MOTIONS)]


def plan_shots(timeline: list[dict], images: dict[int, Path]) -> list[Shot]:
    """One shot per scene of the subtitle timeline ({index, start_s, end_s}); every scene needs
    an image. Shots are contiguous: shot k+1 starts where shot k ends."""
    missing = [s["index"] for s in timeline if s["index"] not in images]
    if missing:
        raise ValueError(f"thiếu ảnh cho cảnh {missing} — tạo ảnh ở bước 1.5 (tab ④)")
    shots = []
    for pos, scene in enumerate(timeline):
        duration = round(scene["end_s"] - scene["start_s"], 3)
        if duration <= 0:
            raise ValueError(f"cảnh {scene['index']} có thời lượng {duration}s")
        shots.append(
            Shot(
                scene["index"], images[scene["index"]], scene["start_s"], duration, motion_for(pos)
            )
        )
    return shots


def clip_frames(shot: Shot, is_last: bool, rs: RenderSettings) -> int:
    """Frames rendered for a shot. Every shot except the last is extended by the transition so
    that, after the cross-fades overlap, each scene still starts exactly with its audio."""
    extra = 0.0 if is_last else rs.transition_s
    return max(1, round((shot.duration_s + extra) * rs.fps))


def transition_offsets(shots: list[Shot]) -> list[float]:
    """Start time of each cross-fade on the output timeline = start of the next scene's audio."""
    origin = shots[0].start_s if shots else 0.0
    return [round(shots[k + 1].start_s - origin, 3) for k in range(len(shots) - 1)]
