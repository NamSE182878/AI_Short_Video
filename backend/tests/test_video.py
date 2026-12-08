"""Tests for roadmap 1.6 + 1.7: composition plan, karaoke ASS, FFmpeg graph/command (no FFmpeg
run), synthesised music expressions, music ducking, the video/music use cases and the API."""

from __future__ import annotations

import json
import os
import time
import wave
from pathlib import Path
from typing import Any, ClassVar

import pytest

from shortvid import services
from shortvid.core import composition, storage, subtitles
from shortvid.core.contracts import Scene, Script, SubtitleCue, VideoRequest, WordTiming
from shortvid.core.providers import (
    ComposerUnavailableError,
    MusicUnavailableError,
    ProviderInfo,
    ProviderKind,
)
from shortvid.providers import composer_ffmpeg, image_placeholder, music_synth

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
    assert "[aout]" not in graph  # no music: the voice is mapped directly


def test_command_mixes_music_ducked_under_voice(tmp_path: Path) -> None:
    comp = composer_ffmpeg.FFmpegComposer(binary="ffmpeg")
    mix = composition.MusicMix(tmp_path / "m.wav", volume_db=-6)
    cmd = comp.command(
        shots(),
        tmp_path / "full.wav",
        tmp_path / "out.mp4",
        composition.settings("preview"),
        cwd=tmp_path,
        music=mix,
    )
    assert cmd.count("-i") == 5 and cmd[cmd.index("-stream_loop") + 3] == str(mix.path)
    assert cmd[cmd.index("-map") + 3] == "[aout]"
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert "[3:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[voice][key]" in graph
    assert "[4:a]" in graph and "volume=-6dB" in graph
    assert "[bed][key]sidechaincompress=threshold=0.03:ratio=8.0" in graph
    assert "afade=t=out:st=4.0:d=2.0" in graph  # video is 6 s long
    assert graph.rstrip().endswith("[aout]")


def test_audio_graph_without_music_is_none() -> None:
    assert composer_ffmpeg.audio_graph(3, None, 6.0) is None


# ------------------------------------------------------------------ synthesised music


def test_moods_and_aliases() -> None:
    assert music_synth.resolve_mood("sad").id == "emotional"
    assert music_synth.resolve_mood(" Uplifting ").id == "uplifting"
    assert music_synth.resolve_mood("metal").id == music_synth.DEFAULT_MOOD
    assert music_synth.resolve_mood(None).id == music_synth.DEFAULT_MOOD
    assert music_synth.hz(69) == 440.0 and music_synth.hz(57) == 220.0
    ids = [m for m, _ in music_synth.SynthMusic(binary="ffmpeg").moods()]
    assert ids == ["calm", "uplifting", "energetic", "emotional"]


def test_expression_uses_only_ffmpeg_variables() -> None:
    import re

    for mood in music_synth.MOODS.values():
        expr = music_synth.expression(mood)
        used = {int(n) for n in re.findall(r"(?:st|ld)\((\d+)", expr)}
        assert used and max(used) <= 9  # FFmpeg has only 10 expression variables
        assert expr.count("(") == expr.count(")")
        assert ("ld(8)" in expr) == bool(mood.arp_s)  # arpeggio only where the mood has one
    with pytest.raises(ValueError):
        music_synth.expression(music_synth.Mood("x", "x", ((1,),) * 5, 1.0))


def test_synth_command(tmp_path: Path) -> None:
    cmd = music_synth.command("ffmpeg", music_synth.MOODS["calm"], 30.0, tmp_path / "m.wav")
    src = cmd[cmd.index("-i") + 1]
    assert src.startswith("aevalsrc=exprs='") and src.endswith(":s=22050:d=30.0")
    post = cmd[cmd.index("-af") + 1]
    assert "lowpass=f=1500" in post and "afade=t=out:st=28.0:d=2" in post
    assert "aresample=48000" in post and cmd[-1].endswith("m.wav")


def test_synth_check_reports_missing_ffmpeg(tmp_path: Path) -> None:
    with pytest.raises(MusicUnavailableError, match="FFmpeg"):
        music_synth.SynthMusic(binary=str(Path("nope") / "ffmpeg.exe")).pick(
            "calm", 5, tmp_path / "m.wav"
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
        music=None,
    ) -> Path:
        self.calls.append(
            {
                "shots": shots,
                "audio": audio_path,
                "settings": settings,
                "ass": subtitles_ass,
                "fonts": fonts_dir,
                "music": music,
            }
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"\x00\x00\x00\x18ftypmp42")
        return out_path


class FakeMusic:
    info: ClassVar[ProviderInfo] = ProviderInfo(
        ProviderKind.MUSIC, "music-synth-builtin", license_id="music-synth-builtin"
    )

    def __init__(self) -> None:
        self.calls: list[tuple[str, float]] = []

    def moods(self) -> list[tuple[str, str]]:
        return [("calm", "Nhẹ nhàng"), ("uplifting", "Tươi sáng")]

    def check(self) -> None:
        return None

    def pick(self, mood: str, min_duration_s: float, out_path: Path) -> Path:
        self.calls.append((mood, min_duration_s))
        write_wav(out_path, min_duration_s)
        return out_path


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> services.Workspace:
    monkeypatch.setenv(storage.ENV_DATA_DIR, str(tmp_path / "data"))
    w = services.Workspace.open("standard", root=ROOT)
    w._providers[(ProviderKind.MUSIC, "music-synth-builtin")] = FakeMusic()
    return w


def fake_music(ws: services.Workspace) -> FakeMusic:
    return ws._providers[(ProviderKind.MUSIC, "music-synth-builtin")]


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
    # 1.7: default template mood, music as long as the video (+1 s), template volume
    assert call["music"].path.name == "background.wav" and call["music"].volume_db == -4
    assert fake_music(ws).calls == [("uplifting", 4.5)] and info["music"] == "uplifting"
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


def test_music_is_reused_switched_and_turned_off(ws: services.Workspace) -> None:
    fake = FakeComposer()
    ws._providers[(ProviderKind.COMPOSER, "ffmpeg-gpl-build")] = fake
    job_id = make_ready_job(ws)
    music = fake_music(ws)

    services.make_video(ws, job_id, "preview")
    services.make_video(ws, job_id, "final")  # same mood + long enough: not made again
    assert len(music.calls) == 1

    info = services.make_video(ws, job_id, "final", "calm")
    assert music.calls[-1][0] == "calm" and info["music"] == "calm"
    assert ws.store.get(job_id)["music"]["mood"] == "calm"  # remembered for the job
    services.make_video(ws, job_id, "final")
    assert len(music.calls) == 2 and services.music_settings(ws, job_id)["mood"] == "calm"

    info = services.make_video(ws, job_id, "final", "none")
    assert info["music"] == "none" and fake.calls[-1]["music"] is None
    # switching music makes the other rendered video stale
    services.make_music(ws, job_id, "uplifting")
    status = services.video_status(ws, job_id)
    assert status["final"]["stale"] is True


def test_make_music_needs_audio_length(ws: services.Workspace) -> None:
    job_id = ws.store.new_job(VideoRequest(idea="x"))
    ws.store.save_script(job_id, Script("T", [Scene(1, "a", "v")]))
    with pytest.raises(services.MissingStepError, match="tab ②"):
        services.make_music(ws, job_id)
    ready = make_ready_job(ws, with_images=False)
    info = services.make_music(ws, ready, "calm")
    assert info["duration_s"] == 4.5 and info["provider"] == "music-synth-builtin"


def test_api_music(ws: services.Workspace) -> None:
    from fastapi.testclient import TestClient

    from shortvid.api.app import create_app

    ws._providers[(ProviderKind.COMPOSER, "ffmpeg-gpl-build")] = FakeComposer()
    job_id = make_ready_job(ws)
    client = TestClient(create_app(ws))
    info = client.get("/api/music").json()
    assert info["provider"] == "music-synth-builtin" and info["ready"] is True
    assert info["rights"]["label"] == "commercial" and info["moods"][0]["id"] == "calm"

    job = client.get(f"/api/jobs/{job_id}").json()
    assert job["music_data"] == {"selected": "uplifting", "selected_source": "synth"}
    job = client.post(f"/api/jobs/{job_id}/music", json={"mood": "calm"}).json()
    m = job["music_data"]
    assert m["mood"] == "calm" and m["selected"] == "calm" and "?v=" in m["url"]
    assert client.get(m["url"]).content[:4] == b"RIFF"

    job = client.post(f"/api/jobs/{job_id}/video", json={"quality": "preview", "music": "none"})
    assert job.json()["video_data"]["preview"]["music"] == "none"
    assert client.post("/api/jobs/nope/music", json={}).status_code == 404
    fresh = ws.store.new_job(VideoRequest(idea="x"))
    ws.store.save_script(fresh, Script("T", [Scene(1, "a", "v")]))
    assert client.post(f"/api/jobs/{fresh}/music", json={}).status_code == 409


# ---------------------------------------------------------------- usage-rights label (1.11)


def test_video_rights_file_lists_what_was_used(ws: services.Workspace) -> None:
    ws._providers[(ProviderKind.COMPOSER, "ffmpeg-gpl-build")] = FakeComposer()
    job_id = make_ready_job(ws)
    ws.store.update(job_id, llm="qwen3-8b", tts={"provider": "vieneu-tts-v3-turbo", "voice": "Mai"})
    info = services.make_video(ws, job_id, "final")
    assert info["rights"]["file"] == "video/final.rights.json"
    path = ws.store.folder(job_id) / "video" / "final.rights.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["label"] == "commercial" and data["conditional"]  # VieNeu, FFmpeg: conditional
    roles = {(c["role"], c["id"]) for c in data["components"]}
    assert {
        ("script", "qwen3-8b"),
        ("voice", "vieneu-tts-v3-turbo"),
        ("subtitles", "align-estimate"),
        ("images", "image-placeholder"),
        ("music", "music-synth-builtin"),
        ("font", "font-be-vietnam-pro"),
        ("composer", "ffmpeg-gpl-build"),
        ("runtime", "comfyui"),
    } <= roles
    images = next(c for c in data["components"] if c["role"] == "images")
    assert images["detail"] == "cảnh 1, 2"
    assert data["disclaimer"] and data["ai_disclosure"]
    # the job view (API) gets the whole label through video_status
    assert services.video_status(ws, job_id)["final"]["rights"]["label"] == "commercial"


def test_video_rights_follow_the_components(ws: services.Workspace) -> None:
    ws._providers[(ProviderKind.COMPOSER, "ffmpeg-gpl-build")] = FakeComposer()
    job_id = make_ready_job(ws)
    ws.store.update(job_id, llm="flux1-dev")  # a non-commercial component -> 🟡
    services.make_video(ws, job_id, "preview", "none")
    data = services.video_rights(ws, job_id, "preview")
    assert data["label"] == "personal" and data["limiting"] == ["flux1-dev"]
    assert not any(c["role"] == "music" for c in data["components"])  # no music, not listed
    ws.store.update(job_id, llm="not-in-registry")
    services.make_video(ws, job_id, "preview", "none")
    assert services.video_rights(ws, job_id, "preview")["label"] == "test"


def test_video_rights_backfilled_for_older_videos(ws: services.Workspace) -> None:
    ws._providers[(ProviderKind.COMPOSER, "ffmpeg-gpl-build")] = FakeComposer()
    job_id = make_ready_job(ws)
    services.make_video(ws, job_id, "final")
    path = ws.store.folder(job_id) / "video" / "final.rights.json"
    path.unlink()  # as if rendered before 1.11
    assert services.video_rights(ws, job_id, "final")["label"] == "commercial"
    assert path.is_file()
    assert services.video_rights(ws, job_id, "preview") is None  # no such video
