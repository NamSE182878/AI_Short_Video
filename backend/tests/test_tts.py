"""Tests for roadmap 1.3: TTS provider (fake SDK), job synthesis with resume, API."""

from __future__ import annotations

import sys
import types
import wave
from pathlib import Path
from typing import ClassVar

import pytest

from shortvid import services
from shortvid.core import storage
from shortvid.core.contracts import Scene, Script, VideoRequest
from shortvid.core.providers import ProviderInfo, ProviderKind, VoiceInfo
from shortvid.providers import tts_vieneu

ROOT = Path(__file__).resolve().parents[2]


def write_wav(path: Path, seconds: float, rate: int = 8000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(seconds * rate))


class FakeTTS:
    """Deterministic synthesizer: 0.1 s of silence per word."""

    info: ClassVar[ProviderInfo] = ProviderInfo(ProviderKind.TTS, "fake-tts", license_id="fake")

    def __init__(self) -> None:
        self.calls: list[tuple[str, str | None]] = []

    def list_voices(self) -> list[VoiceInfo]:
        return [VoiceInfo("A", "Giọng A", featured=True), VoiceInfo("B", "Giọng B")]

    def synthesize(self, text: str, language: str, out_path: Path, voice: str | None = None):
        self.calls.append((text, voice))
        seconds = round(0.1 * len(text.split()), 3)
        write_wav(out_path, seconds)
        return seconds


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> services.Workspace:
    monkeypatch.setenv(storage.ENV_DATA_DIR, str(tmp_path / "data"))
    workspace = services.Workspace.open("standard", root=ROOT)
    fake = FakeTTS()
    workspace._providers[(ProviderKind.TTS, "vieneu-tts-v3-turbo")] = fake
    return workspace


def make_job(ws: services.Workspace, *narrations: str) -> str:
    job_id = ws.store.new_job(VideoRequest(idea="test"))
    script = Script("T", [Scene(i, n, "img") for i, n in enumerate(narrations, start=1)])
    ws.store.save_script(job_id, script)
    ws.store.update(job_id, completed_stages=["script"])
    return job_id


# ------------------------------------------------------------------ provider with a fake SDK


@pytest.fixture
def fake_vieneu(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    calls: list[dict] = []

    class Engine:
        def __init__(self, **kwargs: object) -> None:
            calls.append({"init": kwargs})

        def list_preset_voices(self):
            return [("⭐ Mai Anh — Nữ · Bắc", "Mai Anh"), ("Adam — Nam · Nam", "Adam")]

        def infer(self, text: str, voice: str | None = None):
            calls.append({"infer": text, "voice": voice})
            return text

        def save(self, audio: object, path: str) -> None:
            write_wav(Path(path), 0.5)

    module = types.ModuleType("vieneu")
    module.Vieneu = lambda **kw: Engine(**kw)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "vieneu", module)
    fake_soundfile = types.ModuleType("soundfile")

    def info(path: str) -> object:
        with wave.open(path) as w:
            return types.SimpleNamespace(duration=w.getnframes() / w.getframerate())

    fake_soundfile.info = info  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "soundfile", fake_soundfile)
    monkeypatch.setattr(tts_vieneu.VieNeuV3Turbo, "_engine", None)
    return calls


def test_provider_forces_onnx_and_parses_voices(fake_vieneu: list, tmp_path: Path) -> None:
    tts = tts_vieneu.VieNeuV3Turbo(models_dir=tmp_path)
    voices = tts.list_voices()
    assert voices[0] == VoiceInfo("Mai Anh", "Mai Anh — Nữ · Bắc", "vi", featured=True)
    assert not voices[1].featured
    assert fake_vieneu[0]["init"]["backend"] == "onnx"

    duration = tts.synthesize("Xin chào", "vi", tmp_path / "a" / "x.wav")
    assert duration == 0.5
    assert fake_vieneu[-1] == {"infer": "Xin chào", "voice": tts_vieneu.DEFAULT_VOICE}
    with pytest.raises(ValueError):
        tts.synthesize("  ", "vi", tmp_path / "y.wav")


def test_provider_reports_missing_package(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "vieneu", None)  # import raises ImportError
    monkeypatch.setattr(tts_vieneu.VieNeuV3Turbo, "_engine", None)
    with pytest.raises(tts_vieneu.TTSUnavailableError, match="tts-vieneu"):
        tts_vieneu.VieNeuV3Turbo().list_voices()


def test_hf_cache_goes_to_models_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("HF_HUB_CACHE", raising=False)
    from shortvid.providers.hf_cache import configure_hf_cache

    configure_hf_cache(tmp_path)
    import os

    assert os.environ["HF_HUB_CACHE"] == str(tmp_path / "huggingface" / "hub")


def test_models_dir_order(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(storage.ENV_MODELS_DIR, raising=False)
    assert storage.resolve_models_dir(tmp_path) == tmp_path / "models"
    assert storage.resolve_models_dir(None) == storage.user_data_dir() / "models"
    monkeypatch.setenv(storage.ENV_MODELS_DIR, str(tmp_path / "m"))
    assert storage.resolve_models_dir(tmp_path) == (tmp_path / "m").resolve()


# ------------------------------------------------------------------ services


def test_synthesize_text(ws: services.Workspace) -> None:
    result = services.synthesize_text(ws, "một hai ba", voice="A")
    assert result.path.is_file() and result.path.parent == ws.data_dir / "tts"
    assert result.duration_s == 0.3


def test_synthesize_job_writes_audio_and_resumes(ws: services.Workspace) -> None:
    job_id = make_job(ws, "một hai", "ba bốn năm")
    fake = ws._providers[(ProviderKind.TTS, "vieneu-tts-v3-turbo")]

    script = services.synthesize_job(ws, job_id, voice="A")
    assert [s.duration_s for s in script.scenes] == [0.2, 0.3]
    assert script.scenes[0].audio_path == Path("audio/scene_01.wav")
    assert (ws.store.folder(job_id) / "audio" / "scene_02.wav").is_file()
    job = ws.store.get(job_id)
    assert job["status"] == "audio_ready" and job["completed_stages"] == ["script", "tts"]
    assert job["tts"]["total_duration_s"] == 0.5 and job["tts"]["generated"] == 2

    # resume: same voice + same text -> nothing regenerated
    services.synthesize_job(ws, job_id, voice="A")
    assert len(fake.calls) == 2 and ws.store.get(job_id)["tts"]["generated"] == 0

    # edited scene text -> only that scene again
    script = ws.store.load_script(job_id)
    script.scenes[1].narration = "sửa lại"
    ws.store.save_script(job_id, script)
    services.synthesize_job(ws, job_id, voice="A")
    assert len(fake.calls) == 3

    # other voice -> all scenes; force -> all scenes
    services.synthesize_job(ws, job_id, voice="B")
    assert len(fake.calls) == 5
    services.synthesize_job(ws, job_id, voice="B", force=True)
    assert len(fake.calls) == 7
    assert ws.store.get(job_id)["completed_stages"] == ["script", "tts"]


def test_synthesize_job_without_script(ws: services.Workspace) -> None:
    job_id = ws.store.new_job(VideoRequest(idea="x"))
    with pytest.raises(FileNotFoundError):
        services.synthesize_job(ws, job_id)


def test_rights_labels(ws: services.Workspace) -> None:
    assert ws.rights("vieneu-tts-v3-turbo")["label"] == "commercial_conditional"
    assert ws.rights("qwen3-8b")["label"] == "commercial"
    assert ws.rights("musicgen")["label"] == "personal"
    assert ws.rights("music-library-local")["label"] == "test"
    assert ws.rights("does-not-exist")["label"] == "test"


def test_path_in_job_blocks_escape(ws: services.Workspace) -> None:
    job_id = make_job(ws, "a")
    with pytest.raises(ValueError):
        ws.store.path_in_job(job_id, "../../x.wav")


# ------------------------------------------------------------------ API


def test_api_tts_flow(ws: services.Workspace) -> None:
    from fastapi.testclient import TestClient

    from shortvid.api.app import create_app

    client = TestClient(create_app(ws))
    voices = client.get("/api/tts/voices").json()
    assert voices["provider"] == "vieneu-tts-v3-turbo"
    assert voices["rights"]["label"] == "commercial_conditional"
    assert voices["voices"][0] == {"id": "A", "label": "Giọng A", "featured": True}

    r = client.post("/api/tts", json={"text": "một hai ba", "voice": "B"})
    assert r.status_code == 200, r.text
    assert r.json()["url"].startswith("/media/tts/") and r.json()["duration_s"] == 0.3
    audio = client.get(r.json()["url"])
    assert audio.status_code == 200 and audio.content[:4] == b"RIFF"

    job_id = make_job(ws, "một hai", "ba")
    job = client.post(f"/api/jobs/{job_id}/tts", json={"voice": "A"}).json()
    urls = [s["audio_url"] for s in job["script"]["scenes"]]
    assert urls[0] == f"/media/jobs/{job_id}/audio/scene_01.wav"
    assert client.get(urls[1]).status_code == 200
    assert job["script"]["total_duration_s"] == 0.3

    assert client.post("/api/jobs/nope/tts", json={}).status_code == 404
    assert client.post("/api/tts", json={"text": ""}).status_code == 422


def test_api_tts_unavailable(ws: services.Workspace) -> None:
    from fastapi.testclient import TestClient

    from shortvid.api.app import create_app

    class Broken(FakeTTS):
        def list_voices(self) -> list[VoiceInfo]:
            raise tts_vieneu.TTSUnavailableError("chưa cài")

    ws._providers[(ProviderKind.TTS, "vieneu-tts-v3-turbo")] = Broken()
    client = TestClient(create_app(ws))
    r = client.get("/api/tts/voices")
    assert r.status_code == 503 and "chưa cài" in r.json()["detail"]


def test_rights_include_vietnamese_note(ws: services.Workspace) -> None:
    assert "thương mại" in ws.rights("vieneu-tts-v3-turbo")["user_note"]
