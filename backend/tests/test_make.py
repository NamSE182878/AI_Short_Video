"""Tests for roadmap 1.8: the whole pipeline (`make_all`), its progress record, the CLI command
and the background API — every model is faked (no GPU, network or FFmpeg)."""

from __future__ import annotations

import json
import wave
from pathlib import Path
from typing import Any, ClassVar

import pytest

from shortvid import cli, services
from shortvid.core import storage, subtitles
from shortvid.core.contracts import WordTiming
from shortvid.core.providers import ImageUnavailableError, ProviderInfo, ProviderKind, VoiceInfo
from shortvid.providers import llm_ollama

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = {
    "title": "Uống nước đúng cách",
    "scenes": [
        {"narration": "Bạn đã uống đủ nước hôm nay chưa?", "visual_prompt": "glass of water"},
        {"narration": "Hãy uống một cốc ngay khi thức dậy.", "visual_prompt": "morning kitchen"},
    ],
}


def write_wav(path: Path, seconds: float, rate: int = 8000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(seconds * rate))


class FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *exc: object) -> None:
        return None


class FakeTTS:
    info: ClassVar[ProviderInfo] = ProviderInfo(ProviderKind.TTS, "fake-tts", license_id="fake")

    def list_voices(self) -> list[VoiceInfo]:
        return [VoiceInfo("A", "Giọng A")]

    def synthesize(self, text: str, language: str, out_path: Path, voice: str | None = None):
        seconds = round(0.3 * len(text.split()), 3)
        write_wav(out_path, seconds)
        return seconds


class FakeWhisper:
    info: ClassVar[ProviderInfo] = ProviderInfo(ProviderKind.ASR, "fake", license_id="fake")

    def align(self, audio_path: Path, text: str, language: str) -> list[WordTiming]:
        return subtitles.estimate_words(text, subtitles.wav_duration(audio_path))


class OfflineImage:
    """Like ComfyUI not running: `auto` falls back to placeholder images."""

    info: ClassVar[ProviderInfo] = ProviderInfo(ProviderKind.IMAGE, "fake", license_id="fake")
    megapixels = 0.01

    def check(self) -> None:
        raise ImageUnavailableError("ComfyUI chưa chạy")


class FakeMusic:
    info: ClassVar[ProviderInfo] = ProviderInfo(
        ProviderKind.MUSIC, "music-synth-builtin", license_id="music-synth-builtin"
    )

    def moods(self) -> list[tuple[str, str]]:
        return [("calm", "Nhẹ nhàng")]

    def check(self) -> None:
        return None

    def pick(self, mood: str, min_duration_s: float, out_path: Path) -> Path:
        write_wav(out_path, min_duration_s)
        return out_path


class FakeComposer:
    info: ClassVar[ProviderInfo] = ProviderInfo(ProviderKind.COMPOSER, "fake", license_id="fake")

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list[dict[str, Any]] = []

    def check(self) -> None:
        return None

    def compose(self, shots, audio_path, out_path, settings, **kwargs: Any) -> Path:
        if self.fail:
            raise RuntimeError("FFmpeg lỗi (mã 1)")
        self.calls.append({"shots": shots, "settings": settings, **kwargs})
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"\x00\x00\x00\x18ftypmp42")
        return out_path


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> services.Workspace:
    monkeypatch.setenv(storage.ENV_DATA_DIR, str(tmp_path / "data"))

    def fake_urlopen(req, timeout=None):  # noqa: ANN001
        content = json.dumps(SCRIPT, ensure_ascii=False)
        return FakeResponse({"message": {"content": content}, "eval_count": 10})

    monkeypatch.setattr(llm_ollama.urllib.request, "urlopen", fake_urlopen)
    w = services.Workspace.open("standard", root=ROOT)
    w._providers[(ProviderKind.TTS, "vieneu-tts-v3-turbo")] = FakeTTS()
    w._providers[(ProviderKind.ASR, "faster-whisper-small")] = FakeWhisper()
    w._providers[(ProviderKind.IMAGE, "flux1-schnell")] = OfflineImage()
    w._providers[(ProviderKind.MUSIC, "music-synth-builtin")] = FakeMusic()
    w._providers[(ProviderKind.COMPOSER, "ffmpeg-gpl-build")] = FakeComposer()
    return w


def test_make_all_runs_every_step(ws: services.Workspace) -> None:
    seen: list[str] = []
    result = services.make_all(
        ws,
        "uống nước đúng cách",
        services.MakeOptions(target_seconds=10, music="calm"),
        on_progress=lambda st: seen.append(f"{st['current']}:{st['detail']}"),
    )
    job = ws.store.get(result["job_id"])
    assert job["status"] == "video_ready"
    assert job["completed_stages"] == ["script", "tts", "subtitles", "images", "video"]
    assert result["path"].is_file() and result["video"]["music"] == "calm"
    run = job["run"]
    assert run["state"] == "done" and run["error"] is None
    assert [s["state"] for s in run["steps"]] == ["done"] * 5
    assert all(s["elapsed_s"] >= 0 for s in run["steps"])
    assert run["options"]["music"] == "calm"
    # per-scene progress for the slow steps
    assert "tts:cảnh 2/2" in seen and "images:cảnh 2/2" in seen
    # ComfyUI offline -> placeholder images, said once; short script -> warning
    assert any("ảnh tạm" in w for w in run["warnings"])
    assert sum("ảnh tạm" in w for w in run["warnings"]) == 1


def test_make_all_records_the_failed_step_and_keeps_earlier_work(
    ws: services.Workspace,
) -> None:
    ws._providers[(ProviderKind.COMPOSER, "ffmpeg-gpl-build")] = FakeComposer(fail=True)
    with pytest.raises(RuntimeError, match="FFmpeg"):
        services.make_all(ws, "uống nước", services.MakeOptions(target_seconds=10))
    job = ws.store.list(limit=1)[0]
    assert job["status"] == "failed"
    run = job["run"]
    assert run["state"] == "failed" and "FFmpeg" in run["error"]
    assert [s["state"] for s in run["steps"]] == ["done"] * 4 + ["failed"]
    assert "images" in job["completed_stages"]  # finished steps are kept


def test_make_all_needs_an_idea(ws: services.Workspace) -> None:
    with pytest.raises(ValueError):
        services.make_all(ws, "")
    with pytest.raises(FileNotFoundError):
        services.create_job(ws, "x y z", template_id="nope")
    with pytest.raises(LookupError):
        services.create_job(ws, "x y z", llm="no-such-llm")


def test_cli_make(ws: services.Workspace, capsys: pytest.CaptureFixture[str], monkeypatch) -> None:
    monkeypatch.setattr(services.Workspace, "open", classmethod(lambda cls, *a, **k: ws))
    code = cli.main(["make", "uống nước đúng cách", "--seconds", "10", "--quality", "preview"])
    out = capsys.readouterr().out
    assert code == 0
    assert "[1/5] Viết kịch bản: ok" in out and "[5/5] Nhạc nền + ghép video: ok" in out
    assert "! dùng ảnh tạm" in out and "preview.mp4" in out

    ws._providers[(ProviderKind.COMPOSER, "ffmpeg-gpl-build")] = FakeComposer(fail=True)
    assert cli.main(["make", "uống nước", "--seconds", "10"]) == 1
    assert "keeps the finished steps" in capsys.readouterr().err


def test_api_make_runs_in_background(ws: services.Workspace) -> None:
    from fastapi.testclient import TestClient

    from shortvid.api.app import create_app

    app = create_app(ws)
    client = TestClient(app)
    assert client.get("/api/make").json() == {"running": None}
    res = client.post("/api/make", json={"idea": "uống nước đúng cách", "target_seconds": 10})
    job_id = res.json()["job_id"]
    app.state.make_thread.join(timeout=30)
    job = client.get(f"/api/jobs/{job_id}").json()
    assert job["run"]["state"] == "done" and job["video_data"]["final"]["url"]
    assert client.get("/api/make").json() == {"running": None}

    assert client.post("/api/make", json={"idea": "ab"}).status_code == 422
    assert client.post("/api/make", json={"idea": "abc", "template": "nope"}).status_code == 404
    assert client.post("/api/make", json={"idea": "abc", "llm": "nope"}).status_code == 422
    # the lock was released after each refused request
    res = client.post("/api/make", json={"idea": "uống nước", "target_seconds": 10})
    assert res.status_code == 200
    app.state.make_thread.join(timeout=30)


def test_api_make_refuses_a_second_run(ws: services.Workspace) -> None:
    import threading

    from fastapi.testclient import TestClient

    from shortvid.api.app import create_app

    gate = threading.Event()
    real = services.make_all

    def slow_make_all(*args: Any, **kwargs: Any) -> dict:
        gate.wait(timeout=10)
        return real(*args, **kwargs)

    app = create_app(ws)
    client = TestClient(app)
    services_make = services.make_all
    services.make_all = slow_make_all
    try:
        first = client.post("/api/make", json={"idea": "uống nước", "target_seconds": 10})
        assert first.status_code == 200
        assert client.get("/api/make").json()["running"] == first.json()["job_id"]
        second = client.post("/api/make", json={"idea": "ngủ ngon", "target_seconds": 10})
        assert second.status_code == 409
    finally:
        gate.set()
        app.state.make_thread.join(timeout=30)
        services.make_all = services_make


# ------------------------------------------------------------------ resume (1.9)


class CountingTTS(FakeTTS):
    def __init__(self) -> None:
        self.calls = 0

    def synthesize(self, text: str, language: str, out_path: Path, voice: str | None = None):
        self.calls += 1
        return super().synthesize(text, language, out_path, voice)


def failed_job(ws: services.Workspace, **options: Any) -> str:
    ws._providers[(ProviderKind.COMPOSER, "ffmpeg-gpl-build")] = FakeComposer(fail=True)
    with pytest.raises(RuntimeError):
        services.make_all(ws, "uống nước", services.MakeOptions(target_seconds=10, **options))
    ws._providers[(ProviderKind.COMPOSER, "ffmpeg-gpl-build")] = FakeComposer()
    return ws.store.list(limit=1)[0]["job_id"]


def test_resume_continues_from_the_failed_step(ws: services.Workspace) -> None:
    tts = CountingTTS()
    ws._providers[(ProviderKind.TTS, "vieneu-tts-v3-turbo")] = tts
    job_id = failed_job(ws, music="calm", quality="preview")
    made = tts.calls
    first_start = ws.store.get(job_id)["run"]["started_at"]

    result = services.make_all(ws, job_id=job_id)
    job = ws.store.get(job_id)
    run = job["run"]
    assert [s["state"] for s in run["steps"]] == ["skipped"] * 4 + ["done"]
    assert run["started_at"] != first_start and run["state"] == "done"
    assert tts.calls == made  # no scene was read again
    # the options of the failed run are reused
    assert result["video"]["quality"] == "preview" and result["video"]["music"] == "calm"
    assert job["status"] == "preview_ready" and job["error"] is None


def test_resume_of_a_finished_job_skips_everything(ws: services.Workspace) -> None:
    first = services.make_all(ws, "uống nước", services.MakeOptions(target_seconds=10))
    composer = ws._providers[(ProviderKind.COMPOSER, "ffmpeg-gpl-build")]
    calls = len(composer.calls)
    again = services.make_all(ws, job_id=first["job_id"])
    assert [s["state"] for s in again["steps"]] == ["skipped"] * 5
    assert again["path"] == first["path"] and len(composer.calls) == calls
    # asking for different music recomposes only the last step
    other = services.make_all(
        ws, job_id=first["job_id"], options=services.MakeOptions(music="none")
    )
    assert [s["state"] for s in other["steps"]][-1] == "done"
    assert other["video"]["music"] == "none"


def test_new_audio_invalidates_later_steps(ws: services.Workspace) -> None:
    first = services.make_all(ws, "uống nước", services.MakeOptions(target_seconds=10))
    job_id = first["job_id"]
    assert all(services.pipeline_done(ws, job_id).values())
    services.synthesize_job(ws, job_id, voice="A")  # another voice -> new audio
    done = services.pipeline_done(ws, job_id)
    assert done["tts"] and done["images"] and not done["subtitles"]
    assert not done["video"]  # stale
    again = services.make_all(ws, job_id=job_id)
    states = {s["id"]: s["state"] for s in again["steps"]}
    assert states == {
        "script": "skipped",
        "tts": "skipped",
        "subtitles": "done",
        "images": "skipped",
        "video": "done",
    }


def test_resume_unknown_job(ws: services.Workspace) -> None:
    with pytest.raises(FileNotFoundError):
        services.make_all(ws, job_id="20990101-000000-000000")


def test_cli_resume(
    ws: services.Workspace, capsys: pytest.CaptureFixture[str], monkeypatch
) -> None:
    monkeypatch.setattr(services.Workspace, "open", classmethod(lambda cls, *a, **k: ws))
    assert cli.main(["make"]) == 2
    assert cli.main(["make", "ý tưởng", "--resume", "x"]) == 2
    assert cli.main(["make", "--resume", "nope"]) == 1
    capsys.readouterr()

    ws._providers[(ProviderKind.COMPOSER, "ffmpeg-gpl-build")] = FakeComposer(fail=True)
    assert cli.main(["make", "uống nước", "--seconds", "10", "--music", "calm"]) == 1
    err = capsys.readouterr().err
    job_id = ws.store.list(limit=1)[0]["job_id"]
    assert f"shortvid make --resume {job_id}" in err

    ws._providers[(ProviderKind.COMPOSER, "ffmpeg-gpl-build")] = FakeComposer()
    assert cli.main(["make", "--resume", job_id, "--quality", "preview"]) == 0
    out = capsys.readouterr().out
    assert "[1/5] Viết kịch bản: already done" in out and "[5/5] Nhạc nền + ghép video: ok" in out
    run = ws.store.get(job_id)["run"]
    # flag given now overrides; the rest comes from the failed run
    assert run["options"]["quality"] == "preview" and run["options"]["music"] == "calm"


def test_api_resume_and_interrupted_run(ws: services.Workspace) -> None:
    from fastapi.testclient import TestClient

    from shortvid.api.app import create_app

    job_id = failed_job(ws)
    app = create_app(ws)
    client = TestClient(app)
    assert client.get(f"/api/jobs/{job_id}").json()["run"]["state"] == "failed"

    # a run left "running" by a server that stopped is reported as interrupted
    run = ws.store.get(job_id)["run"]
    ws.store.update(job_id, run={**run, "state": "running"})
    assert client.get(f"/api/jobs/{job_id}").json()["run"]["state"] == "interrupted"

    assert client.post(f"/api/jobs/{job_id}/make").json() == {"job_id": job_id}
    app.state.make_thread.join(timeout=30)
    job = client.get(f"/api/jobs/{job_id}").json()
    assert job["run"]["state"] == "done" and job["status"] == "video_ready"
    assert [s["state"] for s in job["run"]["steps"]][-1] == "done"
    assert client.post("/api/jobs/nope/make").status_code == 404
    assert client.get("/api/make").json() == {"running": None}  # lock released after 404


def test_sensitive_idea_is_refused_everywhere(
    ws: services.Workspace, capsys: pytest.CaptureFixture[str], monkeypatch
) -> None:
    """S.2: no job is made, the CLI exits 2 without a --resume hint, the API answers 422."""
    from fastapi.testclient import TestClient

    from shortvid.api.app import create_app

    idea = "Chiến thắng Bạch Đằng năm 938 diễn ra thế nào"
    monkeypatch.setattr(services.Workspace, "open", classmethod(lambda cls, *a, **k: ws))
    assert cli.main(["make", idea]) == 2
    err = capsys.readouterr().err
    assert "không làm video" in err and "lịch sử" in err and "--resume" not in err
    assert cli.main(["script", idea]) == 2
    assert ws.store.list(limit=5) == []

    client = TestClient(create_app(ws))
    for path in ("/api/make", "/api/script"):
        res = client.post(path, json={"idea": idea, "target_seconds": 10})
        assert res.status_code == 422 and "Nguồn tham khảo" in res.json()["detail"]
    assert client.get("/api/make").json() == {"running": None}


def test_source_lets_a_sensitive_idea_through(
    ws: services.Workspace, tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch
) -> None:
    """S.3: with a long-enough source the idea is written and the source is kept in the job."""
    from fastapi.testclient import TestClient

    from shortvid.api.app import create_app

    idea = "Chiến thắng Bạch Đằng năm 938"
    source = "Năm 938, Ngô Quyền đánh tan quân Nam Hán trên sông Bạch Đằng. " * 5
    client = TestClient(create_app(ws))
    res = client.post("/api/script", json={"idea": idea, "target_seconds": 10, "source": source})
    assert res.status_code == 200
    assert ws.store.get(res.json()["job_id"])["request"]["source"] == source.strip()
    short = client.post("/api/script", json={"idea": idea, "source": "sách sử"})
    assert short.status_code == 422 and "quá ngắn" in short.json()["detail"]

    monkeypatch.setattr(services.Workspace, "open", classmethod(lambda cls, *a, **k: ws))
    file = tmp_path / "nguon.txt"
    file.write_text(source, encoding="utf-8")
    assert cli.main(["script", idea, "--seconds", "10", "--source-file", str(file)]) == 0


def test_job_is_planned_for_the_fitted_length_and_warns(ws: services.Workspace) -> None:
    """S.6: a source too short for the chosen length lowers it and says so."""
    source = "Nguồn: sách giáo khoa Lịch sử 6.\n" + (
        "Năm 938, Ngô Quyền đánh tan quân Nam Hán trên sông Bạch Đằng. " * 10
    )
    job_id = services.create_job(ws, "Chiến thắng Bạch Đằng", target_seconds=60, source=source)
    job = ws.store.get(job_id)
    assert job["request"]["target_seconds"] == 27 and job["requested_seconds"] == 60
    result = services.generate_script(ws, "", job_id=job_id)
    first = result.check.issues[0]
    assert first.code == "source_short" and not first.blocking

    fits = services.create_job(ws, "Chiến thắng Bạch Đằng", target_seconds=20, source=source)
    assert "requested_seconds" not in ws.store.get(fits)
    assert services.source_length_issue(ws.store.get(fits)) is None
    plain = services.create_job(ws, "5 mẹo ngủ ngon", target_seconds=60)
    assert ws.store.get(plain)["request"]["target_seconds"] == 60
