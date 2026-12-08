"""Tests for roadmap 1.5: frame size/prompt rules, placeholder PNG, ComfyUI adapter (mocked
HTTP), the images use case and the API."""

from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Any, ClassVar

import pytest

from shortvid import services
from shortvid.core import storage, visuals
from shortvid.core.contracts import Scene, Script, VideoRequest
from shortvid.core.providers import ImageUnavailableError, ProviderInfo, ProviderKind
from shortvid.providers import image_comfyui, image_placeholder

ROOT = Path(__file__).resolve().parents[2]
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == PNG_MAGIC
    return struct.unpack(">II", data[16:24])


# ------------------------------------------------------------------ core


def test_frame_size_vertical_1mp() -> None:
    assert visuals.frame_size("9:16") == (768, 1344)
    assert visuals.frame_size("1:1") == (1024, 1024)
    w, h = visuals.frame_size("16:9", 0.5)
    assert w > h and w % 64 == 0 and h % 64 == 0


def test_frame_size_rejects_bad_ratio() -> None:
    with pytest.raises(ValueError):
        visuals.frame_size("dọc")
    with pytest.raises(ValueError):
        visuals.parse_aspect("0:16")


def test_build_prompt_and_seed() -> None:
    assert visuals.build_prompt("a cat on a bed.", "cinematic") == "a cat on a bed, cinematic"
    assert visuals.build_prompt("a cat", "") == "a cat"
    assert visuals.scene_seed("job", 1) == visuals.scene_seed("job", 1)
    assert visuals.scene_seed("job", 1) != visuals.scene_seed("job", 1, variant=1)
    assert 0 <= visuals.scene_seed("job", 2) < 2**32


# ------------------------------------------------------------------ placeholder


def test_placeholder_png(tmp_path: Path) -> None:
    gen = image_placeholder.PlaceholderImage()
    out = gen.generate("bầu trời đêm", tmp_path / "a.png", 64, 112, seed=1)
    assert png_size(out) == (64, 112)
    other = gen.generate("bầu trời đêm", tmp_path / "b.png", 64, 112, seed=2)
    assert out.read_bytes() != other.read_bytes()  # colour follows prompt + seed


# ------------------------------------------------------------------ ComfyUI adapter


def test_fill_workflow_keeps_types() -> None:
    graph = {"1": {"inputs": {"seed": "{{seed}}", "text": "{{prompt}}", "n": ["2", 0]}}}
    out = image_comfyui.fill_workflow(graph, {"seed": 7, "prompt": "hi"})
    assert out["1"]["inputs"] == {"seed": 7, "text": "hi", "n": ["2", 0]}
    assert graph["1"]["inputs"]["seed"] == "{{seed}}"  # original untouched
    with pytest.raises(KeyError):
        image_comfyui.fill_workflow(graph, {"seed": 1})


@pytest.mark.parametrize("name", ["flux1_schnell.json", "sdxl_base.json"])
def test_workflow_files_fill_completely(name: str) -> None:
    graph = json.loads((ROOT / "configs" / "workflows" / name).read_text(encoding="utf-8"))
    values = {
        "prompt": "p",
        "negative": "n",
        "seed": 1,
        "width": 768,
        "height": 1344,
        "checkpoint": "x.safetensors",
    }
    filled = json.dumps(image_comfyui.fill_workflow(graph, values))
    assert "{{" not in filled
    assert any(node["class_type"] == "SaveImage" for node in graph.values())


class FakeComfy(image_comfyui.Flux1SchnellComfy):
    """Flux adapter with the HTTP layer replaced by an in-memory ComfyUI."""

    def __init__(self, models: list[str] | None = None, fail: str | None = None) -> None:
        super().__init__(workflows_dir=ROOT / "configs" / "workflows", poll_s=0)
        self.models = models if models is not None else [self.checkpoint]
        self.fail = fail
        self.queued: list[dict[str, Any]] = []
        self.polls = 0

    def _request(self, path: str, payload: dict[str, Any] | None = None, timeout: float = 30.0):
        if self.fail == "offline":
            raise ImageUnavailableError("Không kết nối được ComfyUI")
        if path == "/system_stats":
            return b"{}"
        if path == "/models/checkpoints":
            return json.dumps(self.models).encode()
        if path == "/prompt":
            self.queued.append(payload or {})
            return b'{"prompt_id": "p1"}'
        if path.startswith("/history/"):
            self.polls += 1
            if self.polls < 2:
                return b"{}"  # still running
            if self.fail == "error":
                return b'{"p1": {"status": {"status_str": "error", "messages": ["oom"]}}}'
            img = {"filename": "scene_00001_.png", "subfolder": "shortvid", "type": "output"}
            return json.dumps(
                {"p1": {"outputs": {"9": {"images": [img]}}, "status": {"completed": True}}}
            ).encode()
        if path.startswith("/view?"):
            assert "filename=scene_00001_.png" in path and "subfolder=shortvid" in path
            return PNG_MAGIC + b"fake"
        raise AssertionError(path)


def test_comfy_generate_fills_workflow_and_downloads(tmp_path: Path) -> None:
    gen = FakeComfy()
    gen.check()
    out = gen.generate("a cat", tmp_path / "s.png", 768, 1344, seed=42)
    assert out.read_bytes().startswith(PNG_MAGIC)
    graph = gen.queued[0]["prompt"]
    assert graph["3"]["inputs"]["seed"] == 42 and graph["3"]["inputs"]["steps"] == 4
    assert graph["5"]["inputs"]["width"] == 768 and graph["6"]["inputs"]["text"] == "a cat"
    assert graph["4"]["inputs"]["ckpt_name"] == "flux1-schnell-fp8.safetensors"


def test_comfy_check_reports_missing_model_and_offline() -> None:
    with pytest.raises(ImageUnavailableError, match="thiếu model"):
        FakeComfy(models=[]).check()
    with pytest.raises(ImageUnavailableError, match="ComfyUI"):
        FakeComfy(fail="offline").check()


def test_comfy_reports_generation_error(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="oom"):
        FakeComfy(fail="error").generate("x", tmp_path / "s.png", 64, 64)


def test_comfy_real_http_offline_is_unavailable() -> None:
    gen = image_comfyui.Flux1SchnellComfy(base_url="http://127.0.0.1:9")  # nothing listens
    with pytest.raises(ImageUnavailableError, match="shortvid comfyui"):
        gen.check()


# ------------------------------------------------------------------ use case + API


class FakeImage:
    info: ClassVar[ProviderInfo] = ProviderInfo(ProviderKind.IMAGE, "fake", license_id="fake")
    megapixels = 0.01

    def __init__(self, ready: bool = True) -> None:
        self.ready = ready
        self.calls: list[tuple[str, int]] = []

    def check(self) -> None:
        if not self.ready:
            raise ImageUnavailableError("ComfyUI chưa chạy")

    def generate(self, prompt, out_path, width, height, negative="", seed=0) -> Path:
        self.calls.append((prompt, seed))
        return image_placeholder.write_gradient_png(out_path, width, height, (1, 2, 3), (4, 5, 6))


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> services.Workspace:
    monkeypatch.setenv(storage.ENV_DATA_DIR, str(tmp_path / "data"))
    return services.Workspace.open("standard", root=ROOT)


def use_fake(ws: services.Workspace, ready: bool = True) -> FakeImage:
    fake = FakeImage(ready)
    ws._providers[(ProviderKind.IMAGE, "flux1-schnell")] = fake
    return fake


def make_job(ws: services.Workspace) -> str:
    job_id = ws.store.new_job(VideoRequest(idea="test"))
    scenes = [Scene(1, "Xin chào.", "a sunrise over hills"), Scene(2, "Ngủ ngon.", "a bed")]
    ws.store.save_script(job_id, Script("T", scenes))
    ws.store.update(job_id, completed_stages=["script", "tts", "subtitles"])
    return job_id


def test_make_images_one_png_per_scene_and_resume(ws: services.Workspace) -> None:
    fake = use_fake(ws)
    job_id = make_job(ws)
    data = services.make_images(ws, job_id)
    assert data["method"] == "ai" and data["complete"] and data["generated"] == 2
    first = data["scenes"]["1"]
    assert first["prompt"].startswith("a sunrise over hills, cinematic")
    assert (first["width"], first["height"]) == visuals.frame_size("9:16", 0.01)
    folder = ws.store.folder(job_id)
    assert png_size(folder / "images" / "scene_01.png") == (first["width"], first["height"])
    script = ws.store.load_script(job_id)
    assert script.scenes[1].visual_path == Path("images/scene_02.png")
    job = ws.store.get(job_id)
    assert job["completed_stages"] == ["script", "tts", "subtitles", "images"]

    again = services.make_images(ws, job_id)
    assert again["generated"] == 0 and len(fake.calls) == 2  # resumed, nothing redone


def test_regenerate_one_scene_uses_new_seed(ws: services.Workspace) -> None:
    fake = use_fake(ws)
    job_id = make_job(ws)
    services.make_images(ws, job_id)
    old_seed = fake.calls[0][1]
    data = services.make_images(ws, job_id, scenes=[1], regenerate=True)
    assert data["generated"] == 1 and data["scenes"]["1"]["variant"] == 1
    assert fake.calls[-1][1] != old_seed
    with pytest.raises(ValueError, match="cảnh"):
        services.make_images(ws, job_id, scenes=[9])


def test_changed_description_is_redone(ws: services.Workspace) -> None:
    use_fake(ws)
    job_id = make_job(ws)
    services.make_images(ws, job_id)
    script = ws.store.load_script(job_id)
    script.scenes[0].visual_prompt = "a sunset"
    ws.store.save_script(job_id, script)
    assert services.make_images(ws, job_id)["generated"] == 1


def test_auto_falls_back_to_placeholder_but_keeps_ai_images(ws: services.Workspace) -> None:
    use_fake(ws)
    job_id = make_job(ws)
    services.make_images(ws, job_id)
    ws._providers[(ProviderKind.IMAGE, "flux1-schnell")] = FakeImage(ready=False)
    data = services.make_images(ws, job_id, "auto")
    assert data["method"] == "placeholder" and "ComfyUI" in data["fallback_reason"]
    assert data["generated"] == 0  # placeholder never overwrites an AI image
    assert data["scenes"]["1"]["provider"] == "flux1-schnell"
    with pytest.raises(ImageUnavailableError):
        services.make_images(ws, job_id, "ai")


def test_placeholder_method_needs_nothing(ws: services.Workspace) -> None:
    job_id = make_job(ws)
    data = services.make_images(ws, job_id, "placeholder")
    assert data["provider"] == "image-placeholder" and data["complete"]
    assert png_size(ws.store.folder(job_id) / "images" / "scene_01.png") == (768, 1344)


def test_new_audio_keeps_images(ws: services.Workspace) -> None:
    from test_tts import FakeTTS

    use_fake(ws)
    ws._providers[(ProviderKind.TTS, "vieneu-tts-v3-turbo")] = FakeTTS()
    job_id = make_job(ws)
    services.make_images(ws, job_id)
    services.synthesize_job(ws, job_id, voice="other")
    assert "images" in ws.store.get(job_id)["completed_stages"]


def test_api_images(ws: services.Workspace) -> None:
    from fastapi.testclient import TestClient

    from shortvid.api.app import create_app

    use_fake(ws)
    job_id = make_job(ws)
    client = TestClient(create_app(ws))
    assert client.get(f"/api/jobs/{job_id}").json()["images_data"] is None

    job = client.post(f"/api/jobs/{job_id}/images", json={"scenes": [1]}).json()
    scenes = job["script"]["scenes"]
    assert "image_url" in scenes[0] and "image_url" not in scenes[1]
    assert job["images_data"]["complete"] is False
    assert client.get(scenes[0]["image_url"]).content[:8] == PNG_MAGIC

    first_url = scenes[0]["image_url"]
    job = client.post(f"/api/jobs/{job_id}/images", json={"scenes": [1], "regenerate": True})
    assert job.json()["script"]["scenes"][0]["image"]["variant"] == 1
    assert job.json()["script"]["scenes"][0]["image_url"] != first_url  # cache busted

    info = client.get("/api/image").json()
    assert info["provider"] == "flux1-schnell" and info["ready"] is True
    assert info["rights"]["label"] == "commercial"

    assert client.post("/api/jobs/nope/images", json={}).status_code == 404
    assert client.post(f"/api/jobs/{job_id}/images", json={"method": "x"}).status_code == 422
    assert client.post(f"/api/jobs/{job_id}/images", json={"scenes": [9]}).status_code == 422
    ws._providers[(ProviderKind.IMAGE, "flux1-schnell")] = FakeImage(ready=False)
    assert client.post(f"/api/jobs/{job_id}/images", json={"method": "ai"}).status_code == 503
