"""Script writer backed by a local Ollama server (REST API, stdlib only).

Profiles name the model weights (license id), e.g. `llm = "qwen3-8b"`; each id below maps
to an Ollama model tag. Ollama itself is the `ollama` runtime entry in the registry.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, ClassVar

from shortvid.core.contracts import Scene, Script, VideoRequest
from shortvid.core.providers import ProviderInfo, ProviderKind
from shortvid.core.registry import register
from shortvid.core.script_check import ScriptFormatError, words_per_second
from shortvid.core.storage import script_to_dict

DEFAULT_HOST = "http://127.0.0.1:11434"


class OllamaError(RuntimeError):
    """Ollama unreachable or returned an HTTP error (not retried by the quality loop)."""


SCRIPT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "scenes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "narration": {"type": "string"},
                    "visual_prompt": {"type": "string"},
                },
                "required": ["narration", "visual_prompt"],
            },
        },
    },
    "required": ["title", "scenes"],
}

LANGUAGE_NAMES = {"vi": "tiếng Việt", "en": "English"}


def build_prompt(request: VideoRequest, template: dict) -> tuple[str, str]:
    """Return (system, user) messages built from the request and the content template."""
    script = template.get("script", {})
    visuals = template.get("visuals", {})
    lo, hi = template.get("scene_count", [5, 8])
    lang = LANGUAGE_NAMES.get(request.language, request.language)
    words = round(request.target_seconds * words_per_second(request.language))
    per_scene = round(words / ((lo + hi) / 2))
    structure = "\n".join(f"- {s}" for s in script.get("structure", []))
    rules = "\n".join(f"- {r}" for r in script.get("rules", []))
    system = (
        "Bạn là biên kịch video ngắn (TikTok/Reels/Shorts). "
        "Chỉ trả về JSON đúng schema, không giải thích."
    )
    secs = request.target_seconds
    user = f"""Viết kịch bản video dọc {request.aspect_ratio} dài khoảng {secs} giây.

Ý tưởng: {request.idea}

Yêu cầu:
- Lời thoại (narration) viết hoàn toàn bằng {lang}, không chèn từ của ngôn ngữ khác.
- Tổng lời thoại khoảng {words} từ (đếm theo tiếng), chia thành {lo}-{hi} cảnh, \
mỗi cảnh khoảng {per_scene} từ (2-3 câu ngắn). Đừng viết quá ngắn.
- Giọng văn: {script.get("tone", "rõ ràng, gần gũi")}.
- Cấu trúc:
{structure}
- Quy tắc:
{rules}
- visual_prompt: mô tả hình ảnh cho cảnh đó bằng TIẾNG ANH, cụ thể, phong cách: \
{visuals.get("style", "cinematic")}. Không yêu cầu chữ trong ảnh.

Trả về JSON: {{"title": "...", "scenes": [{{"narration": "...", "visual_prompt": "..."}}]}}"""
    return system, user


def parse_script(raw: str) -> Script:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ScriptFormatError(f"model did not return valid JSON: {exc}") from exc
    scenes_data = data.get("scenes") if isinstance(data, dict) else None
    if not isinstance(scenes_data, list) or not scenes_data:
        raise ScriptFormatError("model returned no scenes")
    scenes = []
    for i, s in enumerate(scenes_data, start=1):
        narration = str(s.get("narration", "")).strip()
        visual = str(s.get("visual_prompt", "")).strip()
        if narration:
            scenes.append(Scene(index=i, narration=narration, visual_prompt=visual))
    if not scenes:
        raise ScriptFormatError("all scenes were empty")
    for i, scene in enumerate(scenes, start=1):
        scene.index = i
    return Script(title=str(data.get("title", "")).strip() or "Không tiêu đề", scenes=scenes)


class OllamaScriptWriter:
    """Generic Ollama writer; subclasses below pin the model tag per license id."""

    info: ClassVar[ProviderInfo]
    model: ClassVar[str]

    def __init__(self, host: str | None = None, timeout_s: float = 300.0) -> None:
        self.host = (host or os.environ.get("OLLAMA_HOST") or DEFAULT_HOST).rstrip("/")
        if not self.host.startswith("http"):
            self.host = f"http://{self.host}"
        self.timeout_s = timeout_s
        self.last_stats: dict[str, Any] = {}

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        req = urllib.request.Request(
            f"{self.host}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")[:300]
            raise OllamaError(f"Ollama HTTP {exc.code}: {body}") from exc
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            raise OllamaError(
                f"không kết nối được Ollama tại {self.host} — Ollama đã chạy chưa? ({exc})"
            ) from exc

    def _chat(self, messages: list[dict[str, str]]) -> str:
        data = self._post(
            "/api/chat",
            {
                "model": self.model,
                "messages": messages,
                "format": SCRIPT_SCHEMA,
                "think": False,
                "stream": False,
                "options": {"temperature": 0.7},
            },
        )
        eval_count = data.get("eval_count") or 0
        eval_ns = data.get("eval_duration") or 0
        prev = self.last_stats
        self.last_stats = {
            "model": self.model,
            "calls": prev.get("calls", 0) + 1,
            "total_s": round(prev.get("total_s", 0) + (data.get("total_duration") or 0) / 1e9, 2),
            "load_s": round(prev.get("load_s", 0) + (data.get("load_duration") or 0) / 1e9, 2),
            "tokens": prev.get("tokens", 0) + eval_count,
            "tokens_per_s": round(eval_count / (eval_ns / 1e9), 1) if eval_ns else None,
        }
        return data.get("message", {}).get("content", "")

    def write_script(self, request: VideoRequest, template: dict) -> Script:
        system, user = build_prompt(request, template)
        content = self._chat(
            [{"role": "system", "content": system}, {"role": "user", "content": user}]
        )
        return parse_script(content)

    def revise_script(
        self, request: VideoRequest, template: dict, script: Script, problems: list[str]
    ) -> Script:
        system, user = build_prompt(request, template)
        previous = json.dumps(script_to_dict(script), ensure_ascii=False)
        fix = "\n".join(
            [
                "Kịch bản trên chưa đạt. Sửa các lỗi sau, giữ nguyên phần đã tốt:",
                *(f"- {p}" for p in problems),
                "Trả về toàn bộ kịch bản JSON đã sửa.",
            ]
        )
        content = self._chat(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
                {"role": "assistant", "content": previous},
                {"role": "user", "content": fix},
            ]
        )
        return parse_script(content)


@register
class Qwen3_4B(OllamaScriptWriter):
    info = ProviderInfo(ProviderKind.LLM, "qwen3-4b", license_id="qwen3-4b", min_vram_gb=3)
    model = "qwen3:4b"


@register
class Qwen3_8B(OllamaScriptWriter):
    info = ProviderInfo(ProviderKind.LLM, "qwen3-8b", license_id="qwen3-8b", min_vram_gb=6)
    model = "qwen3:8b"


@register
class Qwen3_14B(OllamaScriptWriter):
    info = ProviderInfo(ProviderKind.LLM, "qwen3-14b", license_id="qwen3-14b", min_vram_gb=10)
    model = "qwen3:14b"
