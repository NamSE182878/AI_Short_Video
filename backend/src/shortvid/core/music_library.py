"""The user's licensed music library (roadmap 1.13): audio files + one license sheet per track.

Layout of the library folder (`<data dir>/music-library/` by default):

    my-song.mp3
    my-song.license.toml   <- required; a track without a valid sheet is never used

Pure logic (stdlib only): scan the folder, validate sheets, choose a track for a mood, and turn
a sheet into a LicenseEntry so the per-video label (core.rights) can judge the exact track used.
"""

from __future__ import annotations

import hashlib
import tomllib
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from shortvid.core.licensing import Commercial, LicenseEntry

AUDIO_SUFFIXES = (".mp3", ".wav", ".m4a", ".ogg", ".flac")
SHEET_SUFFIX = ".license.toml"
COMPONENT_PREFIX = "music-track:"  # component id of one track in a rights file
REQUIRED = ("title", "license", "commercial", "source_url")


@dataclass(frozen=True)
class Track:
    file: str  # file name inside the library folder
    title: str = ""
    artist: str = ""
    source_url: str = ""  # page the track was downloaded from (proof of origin)
    license: str = ""
    commercial: str = "unknown"
    credit: str = ""  # exact text to paste in the video description; "" = no credit needed
    moods: tuple[str, ...] = ()
    checked_on: str = ""  # date the license was read at source_url (YYYY-MM-DD)
    content_id: bool = False  # the track is known to be registered with YouTube Content ID
    notes: str = ""
    problems: tuple[str, ...] = field(default=())  # why the track cannot be used (Vietnamese)

    @property
    def usable(self) -> bool:
        return not self.problems

    @property
    def component_id(self) -> str:
        return COMPONENT_PREFIX + self.file

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["moods"], data["problems"] = list(self.moods), list(self.problems)
        return data


def sheet_path(audio: Path) -> Path:
    return audio.with_name(audio.stem + SHEET_SUFFIX)


def read_track(audio: Path) -> Track:
    """Track info from the sheet next to `audio`; problems list what is missing or wrong."""
    sheet = sheet_path(audio)
    if not sheet.is_file():
        return Track(file=audio.name, problems=(f"thiếu phiếu giấy phép {sheet.name}",))
    try:
        raw = tomllib.loads(sheet.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        return Track(file=audio.name, problems=(f"phiếu {sheet.name} sai định dạng: {exc}",))
    problems = [f"phiếu thiếu `{key}`" for key in REQUIRED if not str(raw.get(key, "")).strip()]
    commercial = str(raw.get("commercial", "unknown")).strip().lower()
    if commercial not in {c.value for c in Commercial}:
        problems.append(f"`commercial` phải là yes/conditional/no/unknown (đang là '{commercial}')")
        commercial = "unknown"
    moods = raw.get("moods", [])
    if isinstance(moods, str):
        moods = [moods]
    return Track(
        file=audio.name,
        title=str(raw.get("title", "")).strip(),
        artist=str(raw.get("artist", "")).strip(),
        source_url=str(raw.get("source_url", "")).strip(),
        license=str(raw.get("license", "")).strip(),
        commercial=commercial,
        credit=str(raw.get("credit", "")).strip(),
        moods=tuple(str(m).strip().lower() for m in moods if str(m).strip()),
        checked_on=str(raw.get("checked_on", "")).strip(),
        content_id=bool(raw.get("content_id", False)),
        notes=str(raw.get("notes", "")).strip(),
        problems=tuple(problems),
    )


def scan(folder: Path) -> list[Track]:
    """Every audio file in the library folder (not sub-folders), sorted by name."""
    if not folder.is_dir():
        return []
    files = [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_SUFFIXES]
    return [read_track(p) for p in sorted(files, key=lambda p: p.name.lower())]


def choose(tracks: list[Track], mood: str, seed: str = "") -> Track | None:
    """A usable track for the mood (any usable track if none is tagged with it). The same seed
    (e.g. the job id) always gets the same track; a different seed may get another one."""
    usable = [t for t in tracks if t.usable]
    matching = [t for t in usable if mood.lower() in t.moods] or usable
    if not matching:
        return None
    digest = hashlib.sha256(f"{seed}|{mood}".encode()).digest()
    return matching[int.from_bytes(digest[:4], "big") % len(matching)]


def license_entry(track: Track) -> LicenseEntry:
    """The track's sheet as a registry entry, for the per-video label (core.rights)."""
    name = track.title + (f" — {track.artist}" if track.artist else "")
    note = f"Bài nhạc từ thư viện của bạn, giấy phép {track.license or '?'}"
    note += (
        f" (kiểm tra ngày {track.checked_on})."
        if track.checked_on
        else " (chưa ghi ngày kiểm tra)."
    )
    if track.content_id:
        note += " Bài này có đăng ký Content ID: video có thể bị nhận bản quyền/chia doanh thu."
    return LicenseEntry(
        id=track.component_id,
        kind="music",
        name=name or track.file,
        license=track.license or "unknown",
        commercial=Commercial(track.commercial),
        source=track.source_url,
        verified=bool(track.source_url and track.checked_on),
        attribution=bool(track.credit),
        credit=track.credit,
        notes=track.notes,
        user_note=note,
    )


def sheet_template(audio_name: str) -> str:
    """A sheet to fill in (Vietnamese comments) for a new track."""
    return f"""# Phiếu giấy phép cho bài "{audio_name}" — điền đủ rồi lưu lại (UTF-8).
# Bài không có phiếu hợp lệ sẽ không bao giờ được dùng. Hướng dẫn: docs/guides/music-library.md

title = ""          # tên bài
artist = ""         # tác giả / nghệ sĩ
source_url = ""     # trang bạn tải bài này (bằng chứng nguồn gốc)
license = ""        # tên giấy phép, vd. "Pixabay Content License", "CC BY 4.0"
commercial = "unknown"  # yes | conditional | no | unknown — được dùng cho video kiếm tiền không?
credit = ""         # câu ghi công phải dán vào mô tả video; để trống nếu không bắt buộc
moods = ["calm"]    # calm | uplifting | energetic | emotional
checked_on = ""     # ngày bạn đọc giấy phép tại source_url, vd. "2026-12-09"
content_id = false  # true nếu biết bài có đăng ký Content ID (có thể bị nhận bản quyền)
notes = ""
"""
