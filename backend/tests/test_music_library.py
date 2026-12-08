"""Roadmap 1.13: the user's licensed music library — sheets, choice, FFmpeg command, use cases,
per-track rights label, CLI and API. No FFmpeg run (the library provider's FFmpeg call is faked)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from shortvid import cli, services
from shortvid.core import music_library, storage
from shortvid.core.licensing import Commercial
from shortvid.core.providers import MusicUnavailableError, ProviderKind
from shortvid.providers import music_library as library_provider
from test_video import FakeComposer, make_ready_job, write_wav

ROOT = Path(__file__).resolve().parents[2]

SHEET = """title = "{title}"
artist = "Ai đó"
source_url = "https://example.invalid/{title}"
license = "{license}"
commercial = "{commercial}"
credit = "{credit}"
moods = {moods}
checked_on = "{checked_on}"
"""


def add_track(
    folder: Path,
    name: str,
    *,
    commercial: str = "yes",
    license: str = "CC BY 4.0",
    credit: str = "",
    moods: str = '["calm"]',
    checked_on: str = "2026-12-09",
    sheet: bool = True,
) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    audio = folder / name
    write_wav(audio, 2.0)
    if sheet:
        music_library.sheet_path(audio).write_text(
            SHEET.format(
                title=audio.stem,
                license=license,
                commercial=commercial,
                credit=credit,
                moods=moods,
                checked_on=checked_on,
            ),
            encoding="utf-8",
        )
    return audio


# ---------------------------------------------------------------- core


def test_scan_reads_sheets_and_flags_problems(tmp_path: Path) -> None:
    add_track(tmp_path, "b.wav", credit="Music: b")
    add_track(tmp_path, "a.wav", sheet=False)
    bad = add_track(tmp_path, "c.wav")
    music_library.sheet_path(bad).write_text('title = "c"\ncommercial = "maybe"\n', "utf-8")
    (tmp_path / "notes.txt").write_text("x", encoding="utf-8")
    tracks = music_library.scan(tmp_path)
    assert [t.file for t in tracks] == ["a.wav", "b.wav", "c.wav"]
    a, b, c = tracks
    assert not a.usable and "thiếu phiếu" in a.problems[0]
    assert b.usable and b.credit == "Music: b" and b.moods == ("calm",)
    assert not c.usable and any("commercial" in p for p in c.problems)
    assert any("source_url" in p for p in c.problems)
    assert music_library.scan(tmp_path / "missing") == []


def test_broken_toml_is_a_problem(tmp_path: Path) -> None:
    audio = add_track(tmp_path, "x.wav")
    music_library.sheet_path(audio).write_text("title = ", encoding="utf-8")
    assert "sai định dạng" in music_library.read_track(audio).problems[0]


def test_choose_by_mood_and_seed(tmp_path: Path) -> None:
    add_track(tmp_path, "calm1.wav")
    add_track(tmp_path, "calm2.wav")
    add_track(tmp_path, "up.wav", moods='["uplifting"]')
    add_track(tmp_path, "nosheet.wav", sheet=False)
    tracks = music_library.scan(tmp_path)
    picks = {music_library.choose(tracks, "calm", f"job{i}").file for i in range(30)}
    assert picks == {"calm1.wav", "calm2.wav"}  # only tagged + usable tracks
    assert music_library.choose(tracks, "calm", "j") == music_library.choose(tracks, "calm", "j")
    assert music_library.choose(tracks, "uplifting", "j").file == "up.wav"
    # no track tagged with the mood -> any usable track
    assert music_library.choose(tracks, "energetic", "j").file != "nosheet.wav"
    assert music_library.choose([], "calm") is None


def test_license_entry_and_template(tmp_path: Path) -> None:
    track = music_library.read_track(add_track(tmp_path, "t.wav", commercial="no", credit="cr"))
    entry = music_library.license_entry(track)
    assert entry.id == "music-track:t.wav" and entry.commercial is Commercial.NO
    assert entry.attribution and entry.credit == "cr" and entry.verified
    unchecked = music_library.read_track(add_track(tmp_path, "u.wav", checked_on=""))
    assert not music_library.license_entry(unchecked).verified
    text = music_library.sheet_template("song.mp3")
    assert 'commercial = "unknown"' in text and "song.mp3" in text


# ---------------------------------------------------------------- provider


def test_command_loops_normalises_and_fades(tmp_path: Path) -> None:
    cmd = library_provider.command("ffmpeg", tmp_path / "a.mp3", 12.5, tmp_path / "o.wav")
    assert cmd[cmd.index("-stream_loop") + 1] == "-1" and cmd[cmd.index("-t") + 1] == "12.5"
    graph = cmd[cmd.index("-af") + 1]
    assert "loudnorm=I=-21" in graph and "afade=t=out:st=10.5:d=2" in graph


def test_check_explains_an_empty_library(tmp_path: Path) -> None:
    # any existing file stands in for FFmpeg: unit tests run before CI installs it
    lib = library_provider.LibraryMusic(tmp_path, binary=sys.executable)
    with pytest.raises(MusicUnavailableError, match="chưa có bài nào"):
        lib.check()
    add_track(tmp_path, "x.wav", sheet=False)
    with pytest.raises(MusicUnavailableError, match="1 bài chưa có phiếu"):
        lib.check()


# ---------------------------------------------------------------- use cases


class FakeLibrary(library_provider.LibraryMusic):
    """The real library logic; the FFmpeg step just writes a WAV."""

    def check(self) -> None:
        if not any(t.usable for t in self.tracks()):
            raise MusicUnavailableError("chưa có bài nào dùng được")

    def pick(self, mood, min_duration_s, out_path, track=None):  # noqa: ANN001
        self.picked = track or self.choose(mood)
        write_wav(out_path, min_duration_s)
        return out_path


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> services.Workspace:
    monkeypatch.setenv(storage.ENV_DATA_DIR, str(tmp_path / "data"))
    monkeypatch.delenv(storage.ENV_MUSIC_LIBRARY_DIR, raising=False)
    w = services.Workspace.open("standard", root=ROOT)
    w._providers[(ProviderKind.MUSIC, services.MUSIC_LIBRARY)] = FakeLibrary(w.music_library_dir)
    w._providers[(ProviderKind.COMPOSER, "ffmpeg-gpl-build")] = FakeComposer()
    return w


def test_library_dir_and_env(ws: services.Workspace, monkeypatch: pytest.MonkeyPatch) -> None:
    assert ws.music_library_dir == ws.data_dir / "music-library"
    monkeypatch.setenv(storage.ENV_MUSIC_LIBRARY_DIR, str(ws.data_dir / "mine"))
    assert ws.music_library_dir == (ws.data_dir / "mine").resolve()


def test_music_source_names(ws: services.Workspace) -> None:
    assert services.music_source_id(ws, None) == "music-synth-builtin"
    assert services.music_source_id(ws, "library") == services.MUSIC_LIBRARY
    with pytest.raises(ValueError):
        services.music_source_id(ws, "spotify")


def test_video_with_a_library_track_is_labelled_by_its_sheet(ws: services.Workspace) -> None:
    add_track(ws.music_library_dir, "song.wav", credit="Music: song by Ai đó (CC BY 4.0)")
    job_id = make_ready_job(ws)
    info = services.make_music(ws, job_id, "calm", source="library")
    assert info["provider"] == services.MUSIC_LIBRARY and info["source"] == "library"
    assert info["track"]["file"] == "song.wav"
    assert services.music_settings(ws, job_id)["source"] == "library"
    # same choice again -> reused, not redone
    assert services.make_music(ws, job_id, "calm") == info

    services.make_video(ws, job_id, "preview")  # keeps the job's library choice
    data = services.video_rights(ws, job_id, "preview")
    music = next(c for c in data["components"] if c["role"] == "music")
    assert music["id"] == "music-track:song.wav" and music["label"] == "commercial"
    assert data["attribution"] == ["Music: song by Ai đó (CC BY 4.0)"]
    assert ws.store.get(job_id)["video"]["preview"]["music_track"] == "song.wav"


def test_non_commercial_or_unchecked_track_lowers_the_label(ws: services.Workspace) -> None:
    add_track(ws.music_library_dir, "nc.wav", commercial="no", license="CC BY-NC 4.0")
    job_id = make_ready_job(ws)
    services.make_video(ws, job_id, "preview", "calm", "library")
    data = services.video_rights(ws, job_id, "preview")
    assert data["label"] == "personal" and data["limiting"] == ["music-track:nc.wav"]

    (ws.music_library_dir / "nc.wav").unlink()
    music_library.sheet_path(ws.music_library_dir / "nc.wav").unlink()
    add_track(ws.music_library_dir, "u.wav", commercial="unknown", checked_on="")
    services.make_video(ws, job_id, "preview", "calm", "library")  # old track gone -> new pick
    data = services.video_rights(ws, job_id, "preview")
    assert data["label"] == "test" and data["limiting"] == ["music-track:u.wav"]


def test_unchecked_yes_track_warns(ws: services.Workspace) -> None:
    add_track(ws.music_library_dir, "y.wav", checked_on="")
    job_id = make_ready_job(ws)
    services.make_video(ws, job_id, "preview", "calm", "library")
    data = services.video_rights(ws, job_id, "preview")
    assert data["label"] == "commercial"
    assert any("chưa xác minh" in w for w in data["warnings"])


def test_back_to_synth_drops_the_track(ws: services.Workspace) -> None:
    from test_video import FakeMusic

    ws._providers[(ProviderKind.MUSIC, "music-synth-builtin")] = FakeMusic()
    add_track(ws.music_library_dir, "song.wav")
    job_id = make_ready_job(ws)
    services.make_video(ws, job_id, "preview", "calm", "library")
    services.make_video(ws, job_id, "preview", "calm", "synth")
    job = ws.store.get(job_id)
    assert job["music"]["provider"] == "music-synth-builtin" and "track" not in job["music"]
    ids = {c["id"] for c in services.video_rights(ws, job_id, "preview")["components"]}
    assert "music-synth-builtin" in ids and "music-track:song.wav" not in ids


def test_empty_library_fails_clearly(ws: services.Workspace) -> None:
    job_id = make_ready_job(ws)
    with pytest.raises(MusicUnavailableError):
        services.make_music(ws, job_id, "calm", source="library")


def test_write_track_sheet(ws: services.Workspace) -> None:
    add_track(ws.music_library_dir, "new.wav", sheet=False)
    sheet = services.write_track_sheet(ws, "new.wav")
    assert sheet.name == "new.license.toml" and "title" in sheet.read_text(encoding="utf-8")
    with pytest.raises(FileExistsError):
        services.write_track_sheet(ws, "new.wav")
    with pytest.raises(FileNotFoundError):
        services.write_track_sheet(ws, "nope.mp3")


# ---------------------------------------------------------------- CLI + API


def test_cli_library_listing(
    ws: services.Workspace, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(services.Workspace, "open", classmethod(lambda cls, *a, **k: ws))
    add_track(ws.music_library_dir, "ok.wav", credit="Music: ok")
    add_track(ws.music_library_dir, "nc.wav", commercial="no")
    add_track(ws.music_library_dir, "bare.wav", sheet=False)
    assert cli.main(["music", "--library"]) == 0
    out = capsys.readouterr().out
    assert "🟢 ok.wav" in out and "ghi công: Music: ok" in out
    assert "🟡 nc.wav" in out and "✗ bare.wav: KHÔNG dùng" in out
    assert cli.main(["music", "--library-template", "bare.wav"]) == 0
    assert (ws.music_library_dir / "bare.license.toml").is_file()


def test_api_music_library(ws: services.Workspace) -> None:
    from fastapi.testclient import TestClient

    from shortvid.api.app import create_app

    add_track(ws.music_library_dir, "ok.wav")
    add_track(ws.music_library_dir, "bare.wav", sheet=False)
    client = TestClient(create_app(ws))
    info = client.get("/api/music?source=library").json()
    assert info["provider"] == services.MUSIC_LIBRARY and info["ready"] is True
    labels = {t["file"]: t["label"] for t in info["tracks"]}
    assert labels == {"bare.wav": None, "ok.wav": "commercial"}
    assert client.get("/api/music?source=spotify").status_code == 422

    job_id = make_ready_job(ws)
    job = client.post(
        f"/api/jobs/{job_id}/music", json={"mood": "calm", "source": "library"}
    ).json()
    assert job["music_data"]["track"]["file"] == "ok.wav"
    assert job["music_data"]["selected_source"] == "library"
    job = client.post(
        f"/api/jobs/{job_id}/video", json={"quality": "preview", "music_source": "library"}
    ).json()
    rights = job["video_data"]["preview"]["rights"]
    assert any(c["id"] == "music-track:ok.wav" for c in rights["components"])
    data = json.loads(
        (ws.store.folder(job_id) / "video" / "preview.rights.json").read_text(encoding="utf-8")
    )
    assert data["label"] == rights["label"]
