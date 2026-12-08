"""Background music from the user's own licensed library (roadmap 1.13).

The user copies tracks into the library folder with one license sheet each
(core.music_library). This adapter picks a track for the mood, loops it if it is shorter than
the video, evens out its loudness and fades it out — FFmpeg does the audio work.

Rights are per track: the registry entry `music-library-local` only says "see each sheet";
the per-video label (core.rights) judges the exact track from its sheet.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import ClassVar

from shortvid.core import music_library
from shortvid.core.music_library import Track
from shortvid.core.providers import MusicUnavailableError, ProviderInfo, ProviderKind
from shortvid.core.registry import register
from shortvid.providers.composer_ffmpeg import INSTALL_HINT
from shortvid.providers.music_synth import MOODS, ffmpeg_binary

LIBRARY_ID = "music-library-local"
# Library tracks are mastered loud (~-14 LUFS); bring them to about the level of our synthesised
# music so the template's volume_db and the ducking work the same for both sources.
TARGET_LUFS = -21  # measured: synth music ~-21 LUFS (2026-12-09)


def command(binary: str, track: Path, duration_s: float, out_path: Path) -> list[str]:
    seconds = round(duration_s, 2)
    fade_out = max(seconds - 2.0, 0.0)
    post = (
        f"loudnorm=I={TARGET_LUFS}:TP=-2:LRA=11,aresample=48000,"
        f"afade=t=in:d=1,afade=t=out:st={fade_out}:d=2,aformat=channel_layouts=stereo"
    )
    return [
        binary,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-stream_loop",
        "-1",  # loop a short track until the video ends
        "-i",
        str(track),
        "-t",
        str(seconds),
        "-vn",
        "-af",
        post,
        "-c:a",
        "pcm_s16le",
        str(out_path),
    ]


@register
class LibraryMusic:
    info: ClassVar[ProviderInfo] = ProviderInfo(
        ProviderKind.MUSIC, LIBRARY_ID, license_id=LIBRARY_ID
    )

    def __init__(
        self, library_dir: Path | None = None, binary: str | None = None, timeout_s: float = 600.0
    ) -> None:
        self.library_dir = Path(library_dir) if library_dir else Path("music-library")
        self.binary = binary or ffmpeg_binary()
        self.timeout_s = timeout_s

    def tracks(self) -> list[Track]:
        return music_library.scan(self.library_dir)

    def moods(self) -> list[tuple[str, str]]:
        tagged = {m for t in self.tracks() if t.usable for m in t.moods}
        return [(m.id, m.label) for m in MOODS.values() if m.id in tagged or not tagged]

    def check(self) -> None:
        if not self.binary or not Path(self.binary).exists() and not shutil.which(self.binary):
            raise MusicUnavailableError(f"chưa có FFmpeg để xử lý nhạc. Cài bằng: {INSTALL_HINT}")
        tracks = self.tracks()
        if not any(t.usable for t in tracks):
            missing = f" ({len(tracks)} bài chưa có phiếu hợp lệ)" if tracks else ""
            raise MusicUnavailableError(
                f"thư viện nhạc chưa có bài nào dùng được{missing}. Chép nhạc vào "
                f"{self.library_dir} kèm phiếu giấy phép <bài>.license.toml "
                "(`shortvid music --library-template <bài>`), hoặc dùng nhạc tự tạo."
            )

    def choose(self, mood: str, seed: str = "") -> Track:
        self.check()
        track = music_library.choose(self.tracks(), mood, seed)
        assert track is not None  # check() guarantees a usable track
        return track

    def pick(
        self, mood: str, min_duration_s: float, out_path: Path, track: Track | None = None
    ) -> Path:
        track = track or self.choose(mood)
        source = self.library_dir / track.file
        if not source.is_file():
            raise MusicUnavailableError(f"không thấy bài {track.file} trong {self.library_dir}")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        cmd = command(self.binary, source, min_duration_s, out_path)
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout_s,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"xử lý nhạc quá {self.timeout_s:.0f} giây") from exc
        if result.returncode != 0 or not out_path.is_file():
            tail = (result.stderr or "").strip()[-1500:]
            raise RuntimeError(
                f"FFmpeg xử lý bài {track.file} lỗi (mã {result.returncode}): {tail}"
            )
        return out_path
