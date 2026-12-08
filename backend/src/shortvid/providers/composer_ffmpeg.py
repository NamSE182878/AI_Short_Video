"""Video composer with the FFmpeg command-line tool (separate process).

FFmpeg is called as an external program, never linked. The dev machine uses the gyan.dev GPL
"full" build (registry `ffmpeg-gpl-build`): fine for making videos; redistributing FFmpeg in an
installer is decided in roadmap 5.0. Needs the filters zoompan, xfade, eq, ass (libass) and the
encoders libx264 + aac.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import ClassVar

from shortvid.core import composition
from shortvid.core.composition import MusicMix, RenderSettings, Shot
from shortvid.core.providers import ComposerUnavailableError, ProviderInfo, ProviderKind
from shortvid.core.registry import register

ENV_FFMPEG = "SHORTVID_FFMPEG"
REQUIRED_FILTERS = ("zoompan", "xfade", "eq", "ass", "sidechaincompress", "amix")
INSTALL_HINT = "winget install Gyan.FFmpeg (rồi mở lại cửa sổ dòng lệnh)"


def motion_expr(motion: str, frames: int, zoom: float = composition.ZOOM) -> tuple[str, str, str]:
    """zoompan z/x/y expressions for a Ken Burns move over `frames` output frames."""
    n = max(frames - 1, 1)
    p = f"on/{n}"  # progress 0..1
    cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    if motion == "zoom_in":
        return f"1+{zoom}*{p}", cx, cy
    if motion == "zoom_out":
        return f"1+{zoom}-{zoom}*{p}", cx, cy
    if motion == "pan_right":
        return f"1+{zoom}", f"(iw-iw/zoom)*{p}", cy
    if motion == "pan_left":
        return f"1+{zoom}", f"(iw-iw/zoom)*(1-{p})", cy
    raise ValueError(f"unknown motion: {motion}")


def filter_graph(
    shots: list[Shot],
    rs: RenderSettings,
    subtitles_ass: str | None = None,
    fonts_dir: str | None = None,
) -> str:
    """The -filter_complex graph. Inputs 0..n-1 are the shot images; output label [vout]."""
    w, h, ss = rs.width, rs.height, rs.supersample
    parts = []
    for k, shot in enumerate(shots):
        frames = composition.clip_frames(shot, k == len(shots) - 1, rs)
        z, x, y = motion_expr(shot.motion, frames)
        parts.append(
            f"[{k}:v]scale={w * ss}:{h * ss}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={w * ss}:{h * ss},"
            f"zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={w}x{h}:fps={rs.fps},"
            f"setsar=1,format=yuv420p[v{k}]"
        )
    last = "v0"
    for k, offset in enumerate(composition.transition_offsets(shots)):
        out = f"x{k + 1}"
        parts.append(
            f"[{last}][v{k + 1}]xfade=transition=fade:duration={rs.transition_s}:"
            f"offset={offset}[{out}]"
        )
        last = out
    post = f"eq=contrast={rs.contrast}:saturation={rs.saturation}"
    if subtitles_ass:
        post += f",ass=filename='{subtitles_ass}'"
        if fonts_dir:
            post += f":fontsdir='{fonts_dir}'"
    parts.append(f"[{last}]{post},format=yuv420p[vout]")
    return ";\n".join(parts)


def audio_graph(voice: int, music: MusicMix | None, total_s: float) -> str | None:
    """Audio part of the graph (output label [aout]), or None to map the voice directly.
    The voice is split: one copy is heard, the other keys the compressor that ducks the music."""
    if music is None:
        return None
    fmt = "aformat=sample_rates=48000:channel_layouts=stereo"
    fade_out = max(round(total_s - music.fade_out_s, 3), 0.0)
    return ";\n".join(
        [
            f"[{voice}:a]{fmt},asplit=2[voice][key]",
            f"[{voice + 1}:a]{fmt},volume={music.volume_db}dB,"
            f"afade=t=in:d={music.fade_in_s},afade=t=out:st={fade_out}:d={music.fade_out_s}[bed]",
            f"[bed][key]sidechaincompress=threshold={music.duck_threshold}:ratio={music.duck_ratio}"
            f":attack={music.attack_ms}:release={music.release_ms}[ducked]",
            "[voice][ducked]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.97[aout]",
        ]
    )


def _filter_path(path: Path, cwd: Path) -> str:
    """Paths inside a filter graph: relative to the working dir with forward slashes, so no
    drive-letter colon needs escaping. Raises ValueError if on another drive."""
    return Path(os.path.relpath(path, cwd)).as_posix()


@register
class FFmpegComposer:
    info: ClassVar[ProviderInfo] = ProviderInfo(
        ProviderKind.COMPOSER, "ffmpeg-gpl-build", license_id="ffmpeg-gpl-build"
    )

    def __init__(self, binary: str | None = None, timeout_s: float = 1800.0) -> None:
        self.binary = binary or os.environ.get(ENV_FFMPEG) or shutil.which("ffmpeg") or ""
        self.timeout_s = timeout_s

    def check(self) -> None:
        if not self.binary or not Path(self.binary).exists() and not shutil.which(self.binary):
            raise ComposerUnavailableError(f"chưa có FFmpeg. Cài bằng: {INSTALL_HINT}")
        try:
            filters = subprocess.run(
                [self.binary, "-hide_banner", "-filters"],
                capture_output=True,
                text=True,
                timeout=30,
                check=True,
            ).stdout
            encoders = subprocess.run(
                [self.binary, "-hide_banner", "-encoders"],
                capture_output=True,
                text=True,
                timeout=30,
                check=True,
            ).stdout
        except (OSError, subprocess.SubprocessError) as exc:
            raise ComposerUnavailableError(f"không chạy được FFmpeg: {exc}") from exc
        names = {line.split()[1] for line in filters.splitlines() if len(line.split()) > 2}
        missing = [f for f in REQUIRED_FILTERS if f not in names]
        missing += [e for e in ("libx264", "aac") if f" {e} " not in encoders]
        if missing:
            raise ComposerUnavailableError(
                f"FFmpeg thiếu {', '.join(missing)} — cần bản 'full' (vd. {INSTALL_HINT})"
            )

    def command(
        self,
        shots: list[Shot],
        audio_path: Path,
        out_path: Path,
        rs: RenderSettings,
        cwd: Path,
        subtitles_ass: Path | None = None,
        fonts_dir: Path | None = None,
        music: MusicMix | None = None,
    ) -> list[str]:
        total = round(shots[-1].end_s - shots[0].start_s, 3)
        cmd = [self.binary, "-hide_banner", "-loglevel", "error", "-y"]
        for shot in shots:
            cmd += ["-i", str(shot.image)]
        cmd += ["-i", str(audio_path)]
        if music is not None:
            # loop the track in case it is shorter than the video (-t cuts the end)
            cmd += ["-stream_loop", "-1", "-i", str(music.path)]
        graph = filter_graph(
            shots,
            rs,
            _filter_path(subtitles_ass, cwd) if subtitles_ass else None,
            _filter_path(fonts_dir, cwd) if fonts_dir else None,
        )
        mix = audio_graph(len(shots), music, total)
        if mix:
            graph += ";\n" + mix
        cmd += [
            "-filter_complex",
            graph,
            "-map",
            "[vout]",
            "-map",
            "[aout]" if mix else f"{len(shots)}:a",
            "-c:v",
            "libx264",
            "-preset",
            rs.preset,
            "-crf",
            str(rs.crf),
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(rs.fps),
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-t",
            f"{total}",
            "-movflags",
            "+faststart",
            str(out_path),
        ]
        return cmd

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
        self.check()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        cwd = out_path.parent
        if fonts_dir is not None:
            try:
                _filter_path(fonts_dir, cwd)
            except ValueError:  # fonts on another drive: copy next to the video
                local = cwd / "fonts"
                shutil.copytree(fonts_dir, local, dirs_exist_ok=True)
                fonts_dir = local
        cmd = self.command(
            shots, audio_path, out_path, settings, cwd, subtitles_ass, fonts_dir, music
        )
        try:
            result = subprocess.run(
                cmd,
                cwd=cwd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout_s,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"FFmpeg chạy quá {self.timeout_s:.0f} giây") from exc
        if result.returncode != 0 or not out_path.is_file():
            tail = (result.stderr or "").strip()[-1500:]
            raise RuntimeError(f"FFmpeg lỗi (mã {result.returncode}): {tail}")
        return out_path
