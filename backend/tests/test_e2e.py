"""End-to-end tests (roadmap 1.10): idea -> finished MP4 through the real pipeline with the `ci`
profile — fake script writer and narration, estimated subtitles, placeholder images, our own
synthesised music and the real FFmpeg. No model, GPU or network; ~10 s on the dev machine.

Run: `uv run pytest -m e2e` (CI installs FFmpeg first). Skips when FFmpeg is missing.
"""

from __future__ import annotations

import json
import subprocess
import wave
from pathlib import Path

import pytest

from shortvid import cli, services
from shortvid.core import storage
from shortvid.providers import composer_ffmpeg

ROOT = Path(__file__).resolve().parents[2]


def _ffmpeg_ready() -> bool:
    try:
        composer_ffmpeg.FFmpegComposer().check()
    except Exception:  # noqa: BLE001 - any failure means "not available"
        return False
    return True


pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(not _ffmpeg_ready(), reason="FFmpeg (with libass, libx264) not installed"),
]


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> services.Workspace:
    monkeypatch.setenv(storage.ENV_DATA_DIR, str(tmp_path / "data"))
    return services.Workspace.open("ci", root=ROOT)


def probe(path: Path) -> dict:
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,codec_name,width,height,sample_rate:format=duration",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return json.loads(out)


def mean_volume(path: Path) -> float:
    log = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=True,
    ).stderr
    return float(log.split("mean_volume:")[1].split("dB")[0])


def wav_seconds(path: Path) -> float:
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


def test_cli_make_produces_a_playable_vertical_video(
    ws: services.Workspace, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(services.Workspace, "open", classmethod(lambda cls, *a, **k: ws))
    code = cli.main(
        [
            "make",
            "uống đủ nước mỗi ngày",
            "--profile",
            "ci",
            "--seconds",
            "15",
            "--quality",
            "preview",
        ]
    )
    out = capsys.readouterr().out
    assert code == 0, out
    steps, _, rights_text = out.partition("Quyền sử dụng:")
    assert "!" not in steps  # no warnings: the fake script passes the checks
    # 1.11: fake models are test-only -> the video is labelled 🔴, file next to the video
    assert rights_text.startswith(" 🔴 Chỉ thử nghiệm")
    job = ws.store.list(limit=1)[0]
    folder = ws.store.folder(job["job_id"])
    assert job["completed_stages"] == ["script", "tts", "subtitles", "images"]  # preview
    assert job["run"]["state"] == "done"

    # every step left its files in the job folder
    for rel in (
        "script.json",
        "audio/full.wav",
        "subtitles.json",
        "subtitles.srt",
        "images.json",
        "music/background.wav",
        "video/subtitles_preview.ass",
    ):
        assert (folder / rel).is_file(), rel
    assert len(list((folder / "images").glob("scene_*.png"))) == len(
        ws.store.load_script(job["job_id"]).scenes
    )

    video = folder / "video" / "preview.mp4"
    info = probe(video)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    a = next(s for s in info["streams"] if s["codec_type"] == "audio")
    assert (v["codec_name"], v["width"], v["height"]) == ("h264", 720, 1280)
    assert (a["codec_name"], a["sample_rate"]) == ("aac", "48000")
    # the video is as long as the narration (scenes follow the voice timeline)
    narration = wav_seconds(folder / "audio" / "full.wav")
    assert abs(float(info["format"]["duration"]) - narration) < 0.15
    assert abs(narration - 15) < 15 * 0.25  # ~ the requested length
    assert mean_volume(video) > -40  # narration + music are audible

    rights = json.loads((folder / "video" / "preview.rights.json").read_text(encoding="utf-8"))
    assert rights["label"] == "test" and rights["emoji"] == "🔴"
    assert set(rights["limiting"]) == {"fake-llm", "fake-tts"}
    assert {c["role"] for c in rights["components"]} >= {
        "script",
        "voice",
        "subtitles",
        "images",
        "music",
        "font",
        "composer",
    }


def test_resume_after_a_failed_compose(
    ws: services.Workspace, monkeypatch: pytest.MonkeyPatch
) -> None:
    opts = services.MakeOptions(target_seconds=12, quality="preview", music="calm")
    monkeypatch.setenv(composer_ffmpeg.ENV_FFMPEG, str(Path("missing") / "ffmpeg.exe"))
    with pytest.raises(RuntimeError, match="FFmpeg"):
        services.make_all(ws, "ngủ ngon", opts)
    job_id = ws.store.list(limit=1)[0]["job_id"]
    assert ws.store.get(job_id)["run"]["steps"][-1]["state"] == "failed"

    monkeypatch.delenv(composer_ffmpeg.ENV_FFMPEG)
    ws._providers.clear()  # like restarting after fixing the FFmpeg install
    result = services.make_all(ws, job_id=job_id)
    assert [s["state"] for s in result["steps"]] == ["skipped"] * 4 + ["done"]
    assert result["video"]["music"] == "calm" and result["path"].is_file()
    assert ws.store.get(job_id)["status"] == "preview_ready"


def test_api_make_end_to_end(ws: services.Workspace) -> None:
    from fastapi.testclient import TestClient

    from shortvid.api.app import create_app

    app = create_app(ws)
    client = TestClient(app)
    llms = [m["id"] for m in client.get("/api/options").json()["llm_models"]]
    assert "fake-llm" in llms  # the ci profile's own writer is listed
    res = client.post(
        "/api/make",
        json={
            "idea": "đi bộ mỗi sáng",
            "target_seconds": 10,
            "quality": "preview",
            "music": "none",
        },
    )
    job_id = res.json()["job_id"]
    app.state.make_thread.join(timeout=120)
    job = client.get(f"/api/jobs/{job_id}").json()
    assert job["run"]["state"] == "done", job["run"]
    v = job["video_data"]["preview"]
    assert v["music"] == "none" and v["stale"] is False
    assert v["rights"]["label"] == "test" and v["rights"]["reasons"]
    assert client.get(v["url"]).content[4:8] == b"ftyp"


def test_library_track_is_looped_and_labelled(
    ws: services.Workspace, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """1.13: a short track from the user's library (a 3 s tone made here) is looped under a
    longer video, and the label comes from the track's own license sheet."""
    library = tmp_path / "library"
    library.mkdir()
    monkeypatch.setenv(storage.ENV_MUSIC_LIBRARY_DIR, str(library))
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=f=330:d=3", str(library / "t.mp3")],
        check=True,
    )
    (library / "t.license.toml").write_text(
        'title = "Tone"\nsource_url = "https://example.invalid/t"\nlicense = "CC BY 4.0"\n'
        'commercial = "yes"\ncredit = "Music: Tone (CC BY 4.0)"\nmoods = ["calm"]\n'
        'checked_on = "2026-12-09"\n',
        encoding="utf-8",
    )
    opts = services.MakeOptions(
        target_seconds=10, quality="preview", music="calm", music_source="library"
    )
    result = services.make_all(ws, "ngủ ngon", opts)
    folder = ws.store.folder(result["job_id"])
    music = folder / "music" / "background.wav"
    assert wav_seconds(music) > 6  # looped well past the 3 s track
    assert mean_volume(music) > -40
    rights = result["rights"]
    track = next(c for c in rights["components"] if c["role"] == "music")
    assert track["id"] == "music-track:t.mp3" and track["label"] == "commercial"
    assert rights["attribution"] == ["Music: Tone (CC BY 4.0)"]
    assert rights["label"] == "test"  # the ci profile's fake voice still caps the video
