"""Scene images through a ComfyUI server (separate process, HTTP on localhost only).

ComfyUI is GPL-3.0: we never import its code, only call its HTTP API (registry `comfyui`,
docs/legal/vetting/Comfy-Org__ComfyUI-2026-12-08.md). Workflows are API-format JSON files in
configs/workflows/; string values "{{name}}" are replaced at run time (prompt, negative, seed,
width, height, checkpoint). No custom nodes are used.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, ClassVar

from shortvid.core.providers import ImageUnavailableError, ProviderInfo, ProviderKind
from shortvid.core.registry import register

ENV_COMFYUI_URL = "SHORTVID_COMFYUI_URL"
DEFAULT_URL = "http://127.0.0.1:8188"
START_HINT = "cd backend; uv run shortvid comfyui"


def fill_workflow(graph: dict[str, Any], values: dict[str, Any]) -> dict[str, Any]:
    """Copy of an API-format workflow with every "{{key}}" string replaced by values[key]
    (keeps the value's type, so seeds/sizes stay ints)."""

    def sub(node: Any) -> Any:
        if isinstance(node, dict):
            return {k: sub(v) for k, v in node.items()}
        if isinstance(node, list):
            return [sub(v) for v in node]
        if isinstance(node, str) and node.startswith("{{") and node.endswith("}}"):
            key = node[2:-2].strip()
            if key not in values:
                raise KeyError(f"workflow placeholder {{{{{key}}}}} has no value")
            return values[key]
        return node

    return sub(graph)


class ComfyUIImage:
    """Generic ComfyUI adapter; subclasses pin the workflow + checkpoint per license id."""

    info: ClassVar[ProviderInfo]
    workflow: ClassVar[str]  # file name in configs/workflows/
    checkpoint: ClassVar[str]  # file name in ComfyUI/models/checkpoints/
    megapixels: ClassVar[float] = 1.0

    def __init__(
        self,
        workflows_dir: Path | None = None,
        base_url: str | None = None,
        timeout_s: float = 900.0,
        poll_s: float = 0.5,
    ) -> None:
        self.workflows_dir = workflows_dir
        self.base_url = (base_url or os.environ.get(ENV_COMFYUI_URL) or DEFAULT_URL).rstrip("/")
        self.timeout_s = timeout_s
        self.poll_s = poll_s

    # ------------------------------------------------------------ http
    def _request(self, path: str, payload: dict[str, Any] | None = None, timeout: float = 30.0):
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(
            self.base_url + path,
            data=data,
            headers={"Content-Type": "application/json"} if data else {},
            method="POST" if data else "GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:500]
            raise RuntimeError(f"ComfyUI trả lỗi {exc.code}: {detail}") from exc
        except (urllib.error.URLError, OSError) as exc:
            raise ImageUnavailableError(
                f"Không kết nối được ComfyUI ở {self.base_url} ({exc}). Bật bằng: {START_HINT}"
            ) from exc

    def _json(self, path: str, payload: dict[str, Any] | None = None, timeout: float = 30.0):
        return json.loads(self._request(path, payload, timeout) or b"null")

    # ------------------------------------------------------------ provider API
    def check(self) -> None:
        self._json("/system_stats", timeout=3.0)
        models = self._json("/models/checkpoints", timeout=10.0) or []
        if self.checkpoint not in models:
            raise ImageUnavailableError(
                f"ComfyUI đang chạy nhưng thiếu model '{self.checkpoint}' trong "
                "tools/ComfyUI/models/checkpoints."
            )

    def load_workflow(self) -> dict[str, Any]:
        if self.workflows_dir is None:
            raise ImageUnavailableError("chưa cấu hình thư mục configs/workflows")
        path = self.workflows_dir / self.workflow
        return json.loads(path.read_text(encoding="utf-8"))

    def generate(
        self,
        prompt: str,
        out_path: Path,
        width: int,
        height: int,
        negative: str = "",
        seed: int = 0,
    ) -> Path:
        graph = fill_workflow(
            self.load_workflow(),
            {
                "prompt": prompt,
                "negative": negative,
                "seed": seed,
                "width": width,
                "height": height,
                "checkpoint": self.checkpoint,
            },
        )
        queued = self._json("/prompt", {"prompt": graph, "client_id": uuid.uuid4().hex})
        prompt_id = queued["prompt_id"]
        image = self._wait_for_image(prompt_id)
        query = urllib.parse.urlencode(
            {
                "filename": image["filename"],
                "subfolder": image.get("subfolder", ""),
                "type": image.get("type", "output"),
            }
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(self._request(f"/view?{query}", timeout=60.0))
        return out_path

    def _wait_for_image(self, prompt_id: str) -> dict[str, Any]:
        deadline = time.monotonic() + self.timeout_s
        while time.monotonic() < deadline:
            history = self._json(f"/history/{prompt_id}") or {}
            entry = history.get(prompt_id)
            if entry:
                status = entry.get("status") or {}
                if status.get("status_str") == "error":
                    raise RuntimeError(f"ComfyUI lỗi khi tạo ảnh: {status.get('messages')}")
                for output in (entry.get("outputs") or {}).values():
                    for image in output.get("images") or []:
                        return image
                if status.get("completed"):
                    raise RuntimeError("ComfyUI chạy xong nhưng không trả về ảnh nào")
            time.sleep(self.poll_s)
        raise TimeoutError(f"ComfyUI chưa tạo xong ảnh sau {self.timeout_s:.0f} giây")


@register
class Flux1SchnellComfy(ComfyUIImage):
    info = ProviderInfo(
        ProviderKind.IMAGE, "flux1-schnell", license_id="flux1-schnell", min_vram_gb=8
    )
    workflow = "flux1_schnell.json"
    checkpoint = "flux1-schnell-fp8.safetensors"


@register
class SDXLBaseComfy(ComfyUIImage):
    info = ProviderInfo(
        ProviderKind.IMAGE, "sdxl-base-1.0", license_id="sdxl-base-1.0", min_vram_gb=6
    )
    workflow = "sdxl_base.json"
    checkpoint = "sd_xl_base_1.0.safetensors"
