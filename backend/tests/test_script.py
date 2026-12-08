"""Tests for storage, the Ollama script writer (mocked HTTP) and the API."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from shortvid import providers, services
from shortvid.core import script_check, storage
from shortvid.core.contracts import Scene, Script, VideoRequest
from shortvid.core.providers import ProviderKind
from shortvid.core.registry import registry
from shortvid.providers import llm_ollama

ROOT = Path(__file__).resolve().parents[2]

FAKE_SCRIPT = {
    "title": "Ngủ ngon mỗi đêm",
    "scenes": [
        {"narration": "Bạn có hay mất ngủ không?", "visual_prompt": "tired office worker at night"},
        {"narration": "Tắt điện thoại trước khi ngủ.", "visual_prompt": "phone on nightstand"},
        {"narration": "  ", "visual_prompt": "empty scene is dropped"},
    ],
}


class FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._body = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *exc: object) -> None:
        return None


@pytest.fixture
def fake_ollama(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    calls: list[dict] = []

    def fake_urlopen(req, timeout=None):  # noqa: ANN001
        calls.append(json.loads(req.data.decode("utf-8")))
        return FakeResponse(
            {
                "message": {"content": json.dumps(FAKE_SCRIPT, ensure_ascii=False)},
                "total_duration": 2_000_000_000,
                "eval_count": 100,
                "eval_duration": 2_000_000_000,
            }
        )

    monkeypatch.setattr(llm_ollama.urllib.request, "urlopen", fake_urlopen)
    return calls


@pytest.fixture
def workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> services.Workspace:
    monkeypatch.setenv(storage.ENV_DATA_DIR, str(tmp_path / "data"))
    return services.Workspace.open("standard", root=ROOT)


# ------------------------------------------------------------------ storage


def test_resolve_data_dir_order(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(storage.ENV_DATA_DIR, raising=False)
    assert storage.resolve_data_dir(tmp_path) == tmp_path / "data"
    assert storage.resolve_data_dir(None) == storage.user_data_dir()
    monkeypatch.setenv(storage.ENV_DATA_DIR, str(tmp_path / "x"))
    assert storage.resolve_data_dir(tmp_path) == (tmp_path / "x").resolve()


def test_job_store_roundtrip(tmp_path: Path) -> None:
    store = storage.JobStore(tmp_path)
    job_id = store.new_job(VideoRequest(idea="test"), {"llm": "qwen3-8b"})
    script = Script(title="T", scenes=[Scene(index=1, narration="a", visual_prompt="b")])
    store.save_script(job_id, script)
    store.update(job_id, status="script_ready")
    assert store.load_script(job_id) == script
    assert store.get(job_id)["status"] == "script_ready"
    assert [j["job_id"] for j in store.list()] == [job_id]
    with pytest.raises(FileNotFoundError):
        store.folder("../../etc")


# ------------------------------------------------------------------ provider


def test_registered_llm_providers() -> None:
    providers.load_all()
    ids = {c.info.id for c in registry.list(ProviderKind.LLM)}
    assert {"qwen3-4b", "qwen3-8b", "qwen3-14b"} <= ids


def test_build_prompt_uses_template() -> None:
    template = {"scene_count": [3, 4], "script": {"tone": "vui"}, "visuals": {"style": "anime"}}
    system, user = llm_ollama.build_prompt(VideoRequest(idea="mèo", target_seconds=20), template)
    assert "JSON" in system
    assert "mèo" in user and "3-4 cảnh" in user and "anime" in user
    assert f"{round(20 * script_check.words_per_second('vi'))} từ" in user


def test_parse_script_drops_empty_scenes() -> None:
    script = llm_ollama.parse_script(json.dumps(FAKE_SCRIPT))
    assert [s.index for s in script.scenes] == [1, 2]
    with pytest.raises(script_check.ScriptFormatError):
        llm_ollama.parse_script("not json")
    with pytest.raises(script_check.ScriptFormatError):
        llm_ollama.parse_script('{"title": "x", "scenes": []}')


def test_writer_calls_ollama(fake_ollama: list[dict]) -> None:
    writer = llm_ollama.Qwen3_8B(host="localhost:11434")
    script = writer.write_script(VideoRequest(idea="ngủ ngon"), {})
    assert script.title == "Ngủ ngon mỗi đêm"
    assert fake_ollama[0]["model"] == "qwen3:8b"
    assert fake_ollama[0]["think"] is False
    assert fake_ollama[0]["format"] == llm_ollama.SCRIPT_SCHEMA
    assert writer.last_stats["tokens_per_s"] == 50.0


def test_writer_connection_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(req, timeout=None):  # noqa: ANN001
        raise llm_ollama.urllib.error.URLError("refused")

    monkeypatch.setattr(llm_ollama.urllib.request, "urlopen", boom)
    with pytest.raises(llm_ollama.OllamaError, match="Ollama"):
        llm_ollama.Qwen3_8B().write_script(VideoRequest(idea="x"), {})


# ------------------------------------------------------------------ service + API


def test_generate_script_saves_job(workspace: services.Workspace, fake_ollama: list) -> None:
    result = services.generate_script(workspace, "ngủ ngon", target_seconds=30)
    folder = workspace.store.folder(result.job_id)
    assert (folder / "script.json").is_file()
    job = workspace.store.get(result.job_id)
    assert job["status"] == "script_ready" and job["llm"] == "qwen3-8b"
    assert job["request"]["target_seconds"] == 30


def test_api_script_flow(workspace: services.Workspace, fake_ollama: list) -> None:
    from fastapi.testclient import TestClient

    from shortvid.api.app import create_app

    client = TestClient(create_app(workspace))
    assert "ShortVid" in client.get("/").text
    opts = client.get("/api/options").json()
    assert any(m["id"] == "qwen3-8b" for m in opts["llm_models"])
    assert opts["default_llm"] == "qwen3-8b" and any(
        t["id"] == "default" for t in opts["templates"]
    )

    r = client.post("/api/script", json={"idea": "ngủ ngon", "template": "education"})
    assert r.status_code == 200, r.text
    job_id = r.json()["job_id"]
    assert len(r.json()["script"]["scenes"]) == 2
    assert client.get("/api/jobs").json()[0]["job_id"] == job_id
    assert client.get(f"/api/jobs/{job_id}").json()["script"]["title"] == "Ngủ ngon mỗi đêm"

    assert client.post("/api/script", json={"idea": "x" * 5, "template": "nope"}).status_code == 404
    assert client.post("/api/script", json={"idea": ""}).status_code == 422
    assert client.get("/api/jobs/nope").status_code == 404
