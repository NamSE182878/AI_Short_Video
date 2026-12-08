"""Tests for roadmap 1.6: composition plan, karaoke ASS, FFmpeg graph/command (no FFmpeg run),
the video use case and the API."""

from __future__ import annotations

import os
import time
import wave
from pathlib import Path
from typing import Any, ClassVar

import pytest

from shortvid import services
from shortvid.core import composition, storage, subtitles
from shortvid.core.contracts import Scene, Script, SubtitleCue, VideoRequest, WordTiming
from shortvid.core.providers import ComposerUnavailableError, ProviderInfo, ProviderKind
from shortvid.providers import composer_ffmpeg, image_placeholder

ROOT = Path(__file__).resolve().parents[2]
W = WordTiming


def write_wav(path: Path, seconds: float, rate: int = 8000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(seconds * rate))


TIMELINE = [
    {"index": 1, "start_s": 0.0, "end_s": 2.0},
    {"index": 2, "start_s": 2.0, "end_s": 3.5},
    {"index": 3, "start_s": 3.5, "end_s": 6.0},
]


def shots() -> list[composition.Shot]:
    return composition.plan_shots(TIMELINE, {i: Path(f"img{i}.png") for i in (1, 2, 3)})


# ------------------------------------------------------------------ composition plan


def test_settings_and_unknown_quality() -> None:
    assert (composition.settings("final").width, composition.settings("final").height) == (
        1080,
        1920,
    )
    assert composition.settings("preview").height == 1280
    with pytest.raises(ValueError):
        composition.settings("4k")


def test_plan_shots_follow_audio_and_alternate_motion() -> None:
    plan = shots()
    assert [(s.start_s, s.duration_s, s.end_s) for s in plan] == [
        (0.0, 2.0, 2.0),
        (2.0, 1.5, 3.5),
        (3.5, 2.5, 6.0),
    ]
    assert [s.motion for s in plan] == ["zoom_in", "pan_right", "zoom_out"]
    with pytest.raises(ValueError, match="thiếu ảnh cho cảnh \\[3\\]"):
        composition.plan_shots(TIMELINE, {1: Path("a"), 2: Path("b")})


def test_transitions_keep_each_scene_on_its_audio() -> None:
    plan, rs = shots(), composition.settings("final")
    frames = [composition.clip_frames(s, k == 2, rs) for k, s in enumerate(plan)]
    assert frames == [round(2.4 * 30), round(1.9 * 30), round(2.5 * 30)]  # +0.4 s except last
    assert composition.transition_offsets(plan) == [2.0, 3.5]
    # output length after overlaps == audio length
    total = sum(frames) / 30 - 2 * rs.transition_s
    assert total == pytest.approx(6.0, abs=1 / 30)


# ------------------------------------------------------------------ karaoke ASS


def test_ass_highlights_one_word_per_event() -> None:
    words = [W("Xin", 0.0, 0.4), W("chào", 0.4, 0.9), W("{bạn}", 1.0, 1.5)]
    cues = subtitles.group_cues(words, words_per_cue=3)
    ass = subtitles.to_ass(cues, words, 1080, 1920)
    assert "PlayResX: 1080" in ass and "PlayResY: 1920" in ass and "Be Vietnam Pro" in ass
    events = [line for line in ass.splitlines() if line.startswith("Dialogue:")]
    assert len(events) == 3
    yellow = "&H004DD8FF&"
    assert events[1].count(yellow) == 1 and yellow + "\\1a&H00&}chào" in events[1]
    assert "(bạn)" in events[2] and "{bạn}" not in events[2]  # braces escaped
    # back-to-back: each event ends where the next starts, last one holds 0.5 s
    assert events[0].split(",")[1:3] == ["0:00:00.00", "0:00:00.40"]
    assert events[2].split(",")[2] == "0:00:02.00"


def test_ass_hold_stops_at_next_cue_and_falls_back_on_mismatch() -> None:
    cues = [SubtitleCue(0.0, 1.0, "một hai"), SubtitleCue(1.2, 2.0, "ba")]
    ass = subtitles.to_ass(cues, [], 720, 1280)  # no words -> even split per cue
    events = [line for line in ass.splitlines() if line.startswith("Dialogue:")]
    assert len(events) == 3
    assert events[1].split(",")[2] == "0:00:01.20"  # held until the next cue, not +0.5 s


# ------------------------------------------------------------------ FFmpeg graph + command


def test_motion_expressions() -> None:
    z, x, y = composer_ffmpeg.motion_expr("zoom_in", 31)
    assert z == "1+0.12*on/30" and "zoom" in x
    z, x, _ = composer_ffmpeg.motion_expr("pan_left", 1)
    assert z == "1+0.12" and x == "(iw-iw/zoom)*(1-on/1)"
    with pytest.raises(ValueError):
        composer_ffmpeg.motion_expr("spin", 10)


def test_filter_graph_chains_shots() -> None:
    rs = composition.settings("preview")
    graph = composer_ffmpeg.filter_graph(shots(), rs, "video/s.ass", "../fonts")
    assert graph.count("zoompan=") == 3 and graph.count("xfade=") == 2
    assert "offset=2.0[x1]" in graph and "offset=3.5[x2]" in graph
    assert "scale=1440:2560" in graph and "s=720x1280" in graph  # 2x supersampled
    assert graph.endswith("ass=filename='video/s.ass':fontsdir='../fonts',format=yuv420p[vout]")
    assert "[x2]eq=contrast=1.05:saturation=1.1," in graph


def test_command_maps_audio_and_limits_length(tmp_path: Path) -> None:
    comp = composer_ffmpeg.FFmpegComposer(binary="ffmpeg")
    cmd = comp.command(
        shots(),
        tmp_path / "full.wav",
        tmp_path / "v" / "out.mp4",
        composition.settings("final"),
        cwd=tmp_path / "v",
        subtitles_ass=tmp_path / "v" / "s.ass",
    )
    assert cmd.count("-i") == 4 and cmd[cmd.index("-map") + 3] == "3:a"
    assert cmd[cmd.index("-t") + 1] == "6.0" and "libx264" in cmd and "+faststart" in cmd
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert "ass=filename='s.ass'" in graph  # relative to the working dir, no drive colon
    with pytest.raises(NotImplementedError):
        comp.command(
            shots(),
            tmp_path / "a",
            tmp_path / "b",
            composition.settings("final"),
            cwd=tmp_path,
            music_path=tmp_path / "m.mp3",
        )


def test_check_reports_missing_ffmpeg() -> None:
    with pytest.raises(ComposerUnavailableError, match="FFmpeg"):
        composer_ffmpeg.FFmpegComposer(binary=str(Path("nope") / "ffmpeg.exe")).check()


# ------------------------------------------------------------------ use case + API


class FakeComposer:
    info: ClassVar[ProviderInfo] = ProviderInfo(ProviderKind.COMPOSER, "fake", license_id="fake")

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def check(self) -> None:
        return None

    def compose(
        self,
        shots,
        audio_path,
        out_path,
        settings,
        subtitles_ass=None,
        fonts_dir=None,
        music_path=None,
    ) -> Path:
        self.calls.append(
            {
                "shots": shots,
                "audio": audio_path,
                "settings": settings,
                "ass": subtitles_ass,
                "fonts": fonts_dir,
            }
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"\x00\x00\x00\x18ftypmp42")
        return out_path


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> services.Workspace:
    monkeypatch.setenv(storage.ENV_DATA_DIR, str(tmp_path / "data"))
    return services.Workspace.open("standard", root=ROOT)


def make_ready_job(ws: services.Workspace, with_images: bool = True) -> str:
    job_id = ws.store.new_job(VideoRequest(idea="test"))
    scenes = [Scene(1, "Xin chào các bạn.", "sunrise"), Scene(2, "Ngủ ngon nhé!", "bed")]
    for scene, secs in zip(scenes, (2.0, 1.5), strict=True):
        rel = f"audio/scene_{scene.index:02d}.wav"
        write_wav(ws.store.path_in_job(job_id, rel), secs)
        scene.audio_path, scene.duration_s = Path(rel), secs
    ws.store.save_script(job_id, Script("T", scenes))
    ws.store.update(job_id, completed_stages=["script", "tts"])
    services.make_subtitles(ws, job_id, "estimate")
    if with_images:
        services.make_images(ws, job_id, "placeholder")
    return job_id


def test_make_video_writes_ass_and_records_job(ws: services.Workspace) -> None:
    fake = FakeComposer()
    ws._providers[(ProviderKind.COMPOSER, "ffmpeg-gpl-build")] = fake
    job_id = make_ready_job(ws)
    info = services.make_video(ws, job_id, "final")
    assert info["path"] == "video/final.mp4" and info["duration_s"] == 3.5
    call = fake.calls[0]
    assert [s.index for s in call["shots"]] == [1, 2] and call["shots"][1].start_s == 2.0
    assert call["audio"].name == "full.wav" and call["fonts"].name == "ttf"
    assert (call["fonts"] / "BeVietnamPro-Bold.ttf").is_file()
    assert "PlayResY: 1920" in call["ass"].read_text(encoding="utf-8")
    job = ws.store.get(job_id)
    assert job["status"] == "video_ready" and "video" in job["completed_stages"]
    status = services.video_status(ws, job_id)
    assert status["final"]["stale"] is False and "preview" not in status


def test_preview_does_not_mark_job_done(ws: services.Workspace) -> None:
    ws._providers[(ProviderKind.COMPOSER, "ffmpeg-gpl-build")] = FakeComposer()
    job_id = make_ready_job(ws)
    services.make_video(ws, job_id, "preview")
    assert "video" not in ws.store.get(job_id)["completed_stages"]


def test_make_video_requires_previous_steps(ws: services.Workspace) -> None:
    ws._providers[(ProviderKind.COMPOSER, "ffmpeg-gpl-build")] = FakeComposer()
    job_id = make_ready_job(ws, with_images=False)
    with pytest.raises(services.MissingStepError, match="tab ④"):
        services.make_video(ws, job_id)
    fresh = ws.store.new_job(VideoRequest(idea="x"))
    ws.store.save_script(fresh, Script("T", [Scene(1, "a", "v")]))
    with pytest.raises(services.MissingStepError, match="tab ②"):
        services.make_video(ws, fresh)


def test_video_becomes_stale_when_inputs_change(ws: services.Workspace) -> None:
    ws._providers[(ProviderKind.COMPOSER, "ffmpeg-gpl-build")] = FakeComposer()
    job_id = make_ready_job(ws)
    services.make_video(ws, job_id)
    later = time.time() + 5
    os.utime(ws.store.folder(job_id) / "images.json", (later, later))
    assert services.video_status(ws, job_id)["final"]["stale"] is True


def test_api_video(ws: services.Workspace) -> None:
    from fastapi.testclient import TestClient

    from shortvid.api.app import create_app

    ws._providers[(ProviderKind.COMPOSER, "ffmpeg-gpl-build")] = FakeComposer()
    job_id = make_ready_job(ws)
    client = TestClient(create_app(ws))
    assert client.get(f"/api/jobs/{job_id}").json()["video_data"] is None

    job = client.post(f"/api/jobs/{job_id}/video", json={"quality": "preview"}).json()
    v = job["video_data"]["preview"]
    assert v["width"] == 720 and v["url"].startswith("/media/") and "?v=" in v["url"]
    assert client.get(v["url"]).content[4:8] == b"ftyp"

    info = client.get("/api/composer").json()
    assert info["provider"] == "ffmpeg-gpl-build" and info["font_rights"]["label"] == "commercial"

    assert client.post("/api/jobs/nope/video", json={}).status_code == 404
    assert client.post(f"/api/jobs/{job_id}/video", json={"quality": "8k"}).status_code == 422
    other = make_ready_job(ws, with_images=False)
    assert client.post(f"/api/jobs/{other}/video", json={}).status_code == 409


def test_placeholder_images_are_valid_inputs(tmp_path: Path) -> None:
    # the composer accepts what the 1.5 placeholder writes (sanity for the integration test)
    out = image_placeholder.PlaceholderImage().generate("x", tmp_path / "a.png", 64, 112)
    assert out.read_bytes()[:4] == b"\x89PNG"
