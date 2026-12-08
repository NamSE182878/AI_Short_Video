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
