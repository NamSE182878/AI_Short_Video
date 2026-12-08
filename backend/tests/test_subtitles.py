"""Tests for roadmap 1.4: alignment, cue grouping, SRT, subtitle use case and API."""

from __future__ import annotations

import wave
from pathlib import Path
from typing import ClassVar

import pytest

from shortvid import services
from shortvid.core import storage, subtitles
from shortvid.core.contracts import Scene, Script, VideoRequest, WordTiming
from shortvid.core.providers import ProviderInfo, ProviderKind

ROOT = Path(__file__).resolve().parents[2]
W = WordTiming


def write_wav(path: Path, seconds: float, rate: int = 8000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x01\x00" * int(seconds * rate))


# ------------------------------------------------------------------ core


def test_normalize() -> None:
    assert subtitles.normalize("Ngủ,") == "ngủ"
    assert subtitles.normalize("phòng?") == subtitles.normalize("PHÒNG")


def test_align_copies_matched_times_and_keeps_script_text() -> None:
    asr = [W("bạn", 0.0, 0.3), W("ngũ", 0.3, 0.6), W("ngon", 0.6, 1.0)]  # "ngũ" misheard
    out = subtitles.align_words("Bạn ngủ ngon.", asr, 1.2)
    assert [w.text for w in out] == ["Bạn", "ngủ", "ngon."]
    assert (out[0].start_s, out[0].end_s) == (0.0, 0.3)
    assert (out[2].start_s, out[2].end_s) == (0.6, 1.0)
    assert out[0].end_s <= out[1].start_s <= out[1].end_s <= out[2].start_s  # gap filled


def test_align_handles_missing_and_extra_asr_words() -> None:
    asr = [W("một", 0.0, 0.2), W("ờ", 0.2, 0.3), W("bốn", 1.0, 1.2)]
    out = subtitles.align_words("một hai ba bốn", asr, 1.5)
    assert [w.text for w in out] == ["một", "hai", "ba", "bốn"]
    assert 0.2 <= out[1].start_s < out[2].start_s < 1.0  # spread between neighbours
    starts = [w.start_s for w in out]
    assert starts == sorted(starts) and out[-1].end_s <= 1.5


def test_align_without_asr_falls_back_to_estimate() -> None:
    out = subtitles.align_words("một hai ba", [], 3.0)
    assert len(out) == 3 and out[0].start_s < 0.1 and out[-1].end_s <= 3.0


def test_estimate_gives_longer_words_and_pauses_more_time() -> None:
    out = subtitles.estimate_words("à nghiêng. b", 3.0)
    lengths = [w.end_s - w.start_s for w in out]
    assert lengths[1] > lengths[0] and lengths[1] > lengths[2]
    assert out[-1].end_s <= 3.0


def test_group_cues_limits_and_sentence_breaks() -> None:
    words = subtitles.estimate_words("một hai ba bốn năm. sáu bảy", 7.0)
    cues = subtitles.group_cues(words, words_per_cue=3)
    assert [c.text for c in cues] == ["một hai ba", "bốn năm.", "sáu bảy"]
    assert cues[0].start_s == words[0].start_s and cues[0].end_s == words[2].end_s


def test_group_cues_never_leaves_last_word_alone() -> None:
    words = subtitles.estimate_words("và dễ ngủ hơn. Đây", 5.0)
    cues = subtitles.group_cues(words, words_per_cue=3)
    assert [c.text for c in cues] == ["và dễ ngủ hơn.", "Đây"]


def test_group_cues_respects_max_chars() -> None:
    words = subtitles.estimate_words("nghiêng nghiêng nghiêng", 3.0)
    cues = subtitles.group_cues(words, words_per_cue=3, max_chars=16)
    assert [c.text for c in cues] == ["nghiêng", "nghiêng nghiêng"] or all(
        len(c.text) <= 16 for c in cues[:-1]
    )


def test_shift_and_srt() -> None:
    cues = subtitles.group_cues(subtitles.shift([W("Xin", 0, 0.5), W("chào.", 0.5, 1.0)], 61.25))
    srt = subtitles.to_srt(cues)
    assert srt == "1\n00:01:01,250 --> 00:01:02,250\nXin chào.\n"


def test_wav_duration(tmp_path: Path) -> None:
    write_wav(tmp_path / "a.wav", 1.5)
    assert subtitles.wav_duration(tmp_path / "a.wav") == 1.5


def test_concat_wavs(tmp_path: Path) -> None:
    write_wav(tmp_path / "a.wav", 1.0)
    write_wav(tmp_path / "b.wav", 0.5)
    assert services.concat_wavs([tmp_path / "a.wav", tmp_path / "b.wav"], tmp_path / "f.wav") == 1.5
    write_wav(tmp_path / "c.wav", 0.5, rate=16000)
    with pytest.raises(ValueError):
        services.concat_wavs([tmp_path / "a.wav", tmp_path / "c.wav"], tmp_path / "g.wav")


# ------------------------------------------------------------------ use case + API


class FakeWhisper:
    info: ClassVar[ProviderInfo] = ProviderInfo(ProviderKind.ASR, "fake", license_id="fake")

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.calls = 0

    def align(self, audio_path: Path, text: str, language: str) -> list[WordTiming]:
        self.calls += 1
        if self.fail:
            raise RuntimeError("chưa cài faster-whisper")
        return subtitles.estimate_words(text, subtitles.wav_duration(audio_path))


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> services.Workspace:
    monkeypatch.setenv(storage.ENV_DATA_DIR, str(tmp_path / "data"))
    return services.Workspace.open("standard", root=ROOT)


def make_job_with_audio(ws: services.Workspace) -> str:
    job_id = ws.store.new_job(VideoRequest(idea="test"))
    scenes = [Scene(1, "Xin chào các bạn.", "v"), Scene(2, "Ngủ ngon nhé!", "v")]
    for scene, secs in zip(scenes, (2.0, 1.5), strict=True):
        rel = f"audio/scene_{scene.index:02d}.wav"
        write_wav(ws.store.path_in_job(job_id, rel), secs)
        scene.audio_path, scene.duration_s = Path(rel), secs
    ws.store.save_script(job_id, Script("T", scenes))
    ws.store.update(job_id, completed_stages=["script", "tts"])
    return job_id


def test_make_subtitles_writes_files_on_global_timeline(ws: services.Workspace) -> None:
    fake = FakeWhisper()
    ws._providers[(ProviderKind.ASR, "faster-whisper-small")] = fake
    job_id = make_job_with_audio(ws)

    data = services.make_subtitles(ws, job_id)
    assert data["method"] == "whisper" and data["duration_s"] == 3.5 and fake.calls == 2
    assert data["scenes"] == [
        {"index": 1, "start_s": 0.0, "end_s": 2.0},
        {"index": 2, "start_s": 2.0, "end_s": 3.5},
    ]
    second_scene_words = [w for w in data["words"] if w["text"] in ("Ngủ", "ngon", "nhé!")]
    assert all(2.0 <= w["start_s"] <= 3.5 for w in second_scene_words)
    folder = ws.store.folder(job_id)
    assert (folder / "subtitles.srt").read_text(encoding="utf-8").startswith("1\n00:00:00")
    assert subtitles.wav_duration(folder / "audio" / "full.wav") == 3.5
    job = ws.store.get(job_id)
    assert job["completed_stages"] == ["script", "tts", "subtitles"]
    assert services.load_subtitles(ws, job_id)["cues"] == data["cues"]


def test_make_subtitles_auto_falls_back_to_estimate(ws: services.Workspace) -> None:
    ws._providers[(ProviderKind.ASR, "faster-whisper-small")] = FakeWhisper(fail=True)
    job_id = make_job_with_audio(ws)
    data = services.make_subtitles(ws, job_id, "auto")
    assert data["method"] == "estimate" and "faster-whisper" in data["fallback_reason"]
    with pytest.raises(RuntimeError):
        services.make_subtitles(ws, job_id, "whisper")


class FlakyWhisper(FakeWhisper):
    """Works on the first scene, breaks on the second (and returns wrong timings)."""

    def align(self, audio_path: Path, text: str, language: str) -> list[WordTiming]:
        self.calls += 1
        if self.calls > 1:
            raise RuntimeError("whisper crashed mid-run")
        return [WordTiming(w, 9.0, 9.0) for w in text.split()]


def test_auto_fallback_mid_run_redoes_every_scene_with_estimate(ws: services.Workspace) -> None:
    ws._providers[(ProviderKind.ASR, "faster-whisper-small")] = FlakyWhisper()
    job_id = make_job_with_audio(ws)
    data = services.make_subtitles(ws, job_id, "auto")
    assert data["method"] == "estimate" and "mid-run" in data["fallback_reason"]
    assert all(w["start_s"] != 9.0 for w in data["words"])  # no whisper timings left
    assert data["words"][0]["start_s"] < 0.1


def test_make_subtitles_estimate_needs_no_model(ws: services.Workspace) -> None:
    job_id = make_job_with_audio(ws)
    data = services.make_subtitles(ws, job_id, "estimate")
    assert data["provider"] == "align-estimate" and data["cues"]


def test_make_subtitles_requires_audio(ws: services.Workspace) -> None:
    job_id = ws.store.new_job(VideoRequest(idea="x"))
    ws.store.save_script(job_id, Script("T", [Scene(1, "a", "v")]))
    with pytest.raises(FileNotFoundError, match="1.3"):
        services.make_subtitles(ws, job_id)


def test_new_audio_marks_subtitles_stale(ws: services.Workspace) -> None:
    from test_tts import FakeTTS

    ws._providers[(ProviderKind.TTS, "vieneu-tts-v3-turbo")] = FakeTTS()
    job_id = make_job_with_audio(ws)
    services.make_subtitles(ws, job_id, "estimate")
    services.synthesize_job(ws, job_id, voice="other")
    assert "subtitles" not in ws.store.get(job_id)["completed_stages"]


def test_api_subtitles(ws: services.Workspace) -> None:
    from fastapi.testclient import TestClient

    from shortvid.api.app import create_app

    ws._providers[(ProviderKind.ASR, "faster-whisper-small")] = FakeWhisper()
    job_id = make_job_with_audio(ws)
    client = TestClient(create_app(ws))
    assert client.get(f"/api/jobs/{job_id}").json()["subtitles_data"] is None

    job = client.post(f"/api/jobs/{job_id}/subtitles", json={"method": "auto"}).json()
    d = job["subtitles_data"]
    assert d["method"] == "whisper" and d["stale"] is False
    assert client.get(d["srt_url"]).text.startswith("1\r\n00:00:00")
    assert client.get(d["audio_url"]).content[:4] == b"RIFF"
    assert client.get("/api/asr").json()["rights"]["label"] == "commercial"

    assert client.post("/api/jobs/nope/subtitles", json={}).status_code == 404
    assert client.post(f"/api/jobs/{job_id}/subtitles", json={"method": "x"}).status_code == 422
