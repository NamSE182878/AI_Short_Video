"""Script writer backed by a local Ollama server (REST API, stdlib only).

Profiles name the model weights (license id), e.g. `llm = "qwen3-8b"`; each id below maps
to an Ollama model tag. Ollama itself is the `ollama` runtime entry in the registry.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import replace
from typing import Any, ClassVar

from shortvid.core import grounding
from shortvid.core.config import pick_examples
from shortvid.core.contracts import Scene, Script, VideoRequest
from shortvid.core.providers import ProviderInfo, ProviderKind
from shortvid.core.registry import register
from shortvid.core.script_check import (
    ScriptFormatError,
    scene_plan,
    split_sentences,
)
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


def script_schema(template: dict, request: VideoRequest | None = None) -> dict[str, Any]:
    """Ollama structured-output schema for this template. The grammar Ollama builds from it
    enforces the shape (roadmap Q.2), which a small model follows far better than words:
    - `key_facts = true`: sure facts are listed before the scenes;
    - `sentences_per_scene` + sections: exactly the planned number of scenes, each a list of
      exactly N sentences. Sentence length is asked in words in the prompt, not enforced:
      a grammar-forced minLength/maxLength made the model cut words ("lịch史") or pad with
      junk ("'],") — measured 2026-12-09."""
    if request is not None and request.source:
        template = grounding.source_mode_template(template)
    script = template.get("script", {})
    plan = (
        scene_plan(template, request.target_seconds, request.language)
        if request is not None
        else None
    )
    if not script.get("key_facts") and not (plan and plan.sections and plan.sentences_per_scene):
        return SCRIPT_SCHEMA
    props: dict[str, Any] = {"title": SCRIPT_SCHEMA["properties"]["title"]}
    required = ["title"]
    if script.get("key_facts"):
        props["key_facts"] = {"type": "array", "items": {"type": "string"}}
        required.append("key_facts")
    scenes = SCRIPT_SCHEMA["properties"]["scenes"]
    if plan and plan.sections and plan.sentences_per_scene:
        n = plan.sentences_per_scene
        scenes = {
            "type": "array",
            "minItems": plan.scenes,
            "maxItems": plan.scenes,
            "items": {
                "type": "object",
                "properties": {
                    "sentences": {
                        "type": "array",
                        # S.5: with a source, fewer sentences beat padding with invented ones
                        "minItems": 1 if request is not None and request.source else n,
                        "maxItems": n,
                        "items": {"type": "string"},
                    },
                    "visual_prompt": {"type": "string"},
                },
                "required": ["sentences", "visual_prompt"],
            },
        }
    props["scenes"] = scenes
    required.append("scenes")
    return {"type": "object", "properties": props, "required": required}


def uses_sentences(schema: dict[str, Any]) -> bool:
    return "sentences" in schema["properties"]["scenes"]["items"]["properties"]


def script_payload(script: Script, sentences: bool) -> dict[str, Any]:
    """A script in the JSON shape the model writes (to show it its previous attempt)."""
    data = script_to_dict(script)
    scenes = []
    for s in data["scenes"]:
        item: dict[str, Any] = {"visual_prompt": s["visual_prompt"]}
        if sentences:
            item["sentences"] = split_sentences(s["narration"])
        else:
            item["narration"] = s["narration"]
        scenes.append(item)
    return {"title": data["title"], "scenes": scenes}


def _bullets(items: list[str], indent: str = "  ") -> str:
    return "\n".join(f"{indent}- {item}" for item in items)


def build_prompt(request: VideoRequest, template: dict) -> tuple[str, str]:
    """Return (system, user) messages built from the request and the content template."""
    if request.source:
        template = grounding.source_mode_template(template)
    script = template.get("script", {})
    visuals = template.get("visuals", {})
    lo, hi = template.get("scene_count", [5, 8])
    lang = LANGUAGE_NAMES.get(request.language, request.language)
    plan = scene_plan(template, request.target_seconds, request.language)
    max_words = int(script.get("max_words_per_sentence", 20))
    system = (
        "Bạn là biên kịch video ngắn (TikTok/Reels/Shorts) cho người Việt. "
        "Chỉ trả về JSON đúng schema, không giải thích."
    )
    secs = request.target_seconds
    lines = [
        f"Viết kịch bản video dọc {request.aspect_ratio} dài khoảng {secs} giây.",
        "",
        f"Ý tưởng: {request.idea}",
    ]
    if script.get("audience"):
        lines.append(f"Người xem: {script['audience']}")
    if request.source:  # S.3: the only allowed facts
        lines += [
            "",
            "NGUỒN (chỉ được dùng thông tin trong đoạn này):",
            '"""',
            request.source.strip(),
            '"""',
            "- Mọi tên người, địa danh, năm, con số trong lời thoại phải lấy đúng từ NGUỒN.",
            "- Không thêm sự kiện, nhân vật, lời nói, động cơ hay con số nào ngoài NGUỒN, kể cả "
            "điều bạn nghĩ là đúng.",
            "- Kể lại ĐỦ mọi ý trong NGUỒN, theo đúng thứ tự trong NGUỒN, mỗi ý một câu; "
            "đừng bỏ ý nào.",
            "- NGUỒN không đủ ý cho độ dài trên thì viết ngắn hơn; không độn thêm ý.",
        ]
    lines += [
        "",
        "Yêu cầu:",
        f"- Lời thoại (narration) viết hoàn toàn bằng {lang}, không chèn từ của ngôn ngữ khác.",
    ]
    if plan.sections:
        if plan.sentences_per_scene and request.source:
            sentences = f"từ 1 đến {plan.sentences_per_scene} câu (nguồn ít ý thì viết ít câu), "
        elif plan.sentences_per_scene:
            sentences = f"đúng {plan.sentences_per_scene} câu, "
        else:
            sentences = "2-3 câu, "
        per_sentence = round(plan.words_per_scene / (plan.sentences_per_scene or 2))
        lines.append(
            f"- Viết đúng {plan.scenes} cảnh. Mỗi cảnh {sentences}mỗi câu khoảng {per_sentence} "
            f"từ (đếm theo tiếng). Tổng lời thoại khoảng {plan.words} từ."
        )
        lines.append('- Không câu nào được lặp lại; không ghi "Cảnh 1:" vào lời thoại.')
    else:  # older templates: only a list of structure lines
        lines.append(
            f"- Tổng lời thoại khoảng {plan.words} từ (đếm theo tiếng), chia thành {lo}-{hi} "
            f"cảnh, mỗi cảnh khoảng {round(plan.words / ((lo + hi) / 2))} từ (2-3 câu ngắn). "
            "Đừng viết quá ngắn."
        )
    lines.append(f"- Mỗi câu tối đa {max_words} từ, câu ngắn, dễ đọc thành tiếng.")
    lines.append(f"- Giọng văn: {script.get('tone', 'rõ ràng, gần gũi')}.")
    if plan.sections:
        steps = []
        for s in plan.sections:
            scenes = f"Cảnh {s.first}" if s.first == s.last else f"Cảnh {s.first}-{s.last}"
            steps.append(f"{scenes} — {s.name}: {s.guide}" if s.guide else f"{scenes} — {s.name}")
        lines += ["- Kế hoạch cảnh:", _bullets(steps)]
    elif script.get("structure"):
        lines += ["- Cấu trúc:", _bullets(script["structure"], "")]
    if script.get("hooks"):
        lines += [
            "- Câu mở đầu: chọn một kiểu dưới đây, viết câu MỚI hợp ý tưởng (không chép ví dụ):",
            _bullets(script["hooks"]),
        ]
    if script.get("ending"):
        lines.append(f"- Kết thúc: {script['ending']}")
    if script.get("rules"):
        lines += ["- Quy tắc:", _bullets(script["rules"])]
    if script.get("banned_phrases"):
        banned = ", ".join(f'"{b}"' for b in script["banned_phrases"])
        lines.append(f"- Tuyệt đối không dùng các cụm: {banned}.")
    tells = [t for t in script.get("ai_tells", []) if t.get("name")]
    if tells:
        avoid = []
        for t in tells:
            limit = "" if int(t.get("max", 0)) == 0 else f" (tối đa {t['max']} lần cả bài)"
            fix = f" → {t['fix']}" if t.get("fix") else ""
            avoid.append(f"{t['name']}{limit}{fix}")
        lines += ["- Tránh giọng văn AI, viết như người thật nói chuyện:", _bullets(avoid)]
    if int(script.get("max_same_opening", 0)):
        lines.append(
            f"- Không quá {script['max_same_opening']} câu mở đầu bằng cùng hai từ (vd. cùng "
            'tên chủ đề, hay "Nó…"); mở đầu bằng thời điểm, nơi chốn, hành động hoặc gộp câu.'
        )
    if script.get("key_facts"):
        lines.append(
            "- key_facts: TRƯỚC khi viết cảnh, ghi 2-5 sự thật chắc chắn về ý tưởng (tên người, "
            "năm, địa danh, nguyên liệu, cách làm). Lời thoại chỉ dùng các sự thật này; điều gì "
            "không chắc thì không nói."
        )
    lines.append(
        "- visual_prompt: mô tả hình ảnh cho cảnh đó bằng TIẾNG ANH, cụ thể, phong cách: "
        f"{visuals.get('style', 'cinematic')}. Không yêu cầu chữ trong ảnh."
    )
    if visuals.get("rules"):
        lines.append(_bullets(visuals["rules"]))
    facts = '"key_facts": ["..."], ' if script.get("key_facts") else ""
    if plan.sections and plan.sentences_per_scene:
        said = ", ".join(['"..."'] * plan.sentences_per_scene)
        scene = f'{{"sentences": [{said}], "visual_prompt": "..."}}'
    else:
        scene = '{"narration": "...", "visual_prompt": "..."}'
    lines += ["", f'Trả về JSON: {{"title": "...", {facts}"scenes": [{scene}]}}']
    return system, "\n".join(lines)


DEFAULT_TEMPERATURE = 0.7
# S.3: room for a 6000-character source next to the instructions (Ollama's default is smaller
# and silently cuts the start of the prompt). qwen3 8B q4 + this KV cache fits in 8 GB VRAM.
SOURCE_NUM_CTX = 8192


def temperature(template: dict) -> float:
    """Sampling temperature from `[script] temperature` (S.1: lower = fewer invented details)."""
    return float(template.get("script", {}).get("temperature", DEFAULT_TEMPERATURE))


def example_turns(request: VideoRequest, template: dict) -> list[dict[str, str]]:
    """Example scripts (Q.3) as earlier chat turns: a short user request, then the example as
    the assistant's JSON answer. Shown before the real prompt so a small model learns the voice
    from "its own" past answers. Measured 2026-12-09: pasting them inside the instructions made
    qwen3 8B copy whole sentences into unrelated scripts."""
    if request.source:  # S.3: leave the context to the source; examples are not grounded in it
        return []
    script = template.get("script", {})
    picked = pick_examples(
        template.get("examples", []), int(script.get("examples", 0)), request.target_seconds
    )
    turns: list[dict[str, str]] = []
    for ex in picked:
        secs = f" Dài khoảng {ex['target_seconds']} giây." if ex["target_seconds"] else ""
        answer = {
            "title": ex["title"] or ex["idea"],
            "scenes": [{"sentences": s} for s in ex["scenes"]],
        }
        turns += [
            {"role": "user", "content": f"Ý tưởng: {ex['idea']}.{secs}"},
            {"role": "assistant", "content": json.dumps(answer, ensure_ascii=False)},
        ]
    return turns


# "Cảnh 2:" / "Scene 2 -" labels a model sometimes copies from the scene plan into the narration
SCENE_LABEL = re.compile(r"^\s*(?:cảnh|scene)\s*\d+\s*[:.\-–—]\s*", re.IGNORECASE)


def _end_sentence(text: str) -> str:
    """Sentences from a list often lack the final stop; without it the voice does not pause
    and the length check sees one long sentence."""
    return text if text[-1] in ".!?…" else f"{text}."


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
        if isinstance(s.get("sentences"), list):
            parts = [SCENE_LABEL.sub("", str(x)).strip() for x in s["sentences"]]
            narration = " ".join(_end_sentence(x) for x in parts if x)
        else:
            narration = SCENE_LABEL.sub("", str(s.get("narration", ""))).strip()
        visual = str(s.get("visual_prompt", "")).strip()
        if narration:
            scenes.append(Scene(index=i, narration=narration, visual_prompt=visual))
    if not scenes:
        raise ScriptFormatError("all scenes were empty")
    for i, scene in enumerate(scenes, start=1):
        scene.index = i
    return Script(title=str(data.get("title", "")).strip() or "Không tiêu đề", scenes=scenes)


# ---------------------------------------------------------------- S.5: judge sentences vs source

# Vietnamese labels the model picks from; mapped to core verdicts. Evidence comes before the
# verdict so the model looks for the supporting passage first.
_VERDICT_LABELS = {
    "dung_nguon": grounding.SUPPORTED,
    "them_ngoai_nguon": grounding.NOT_IN_SOURCE,
    "trai_nguon": grounding.CONTRADICTS,
}

SOURCE_CHECK_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "bang_chung": {"type": "string"},
                    "ly_do": {"type": "string"},
                    "ket_luan": {"type": "string", "enum": list(_VERDICT_LABELS)},
                },
                "required": ["id", "bang_chung", "ly_do", "ket_luan"],
            },
        }
    },
    "required": ["items"],
}

SOURCE_CHECK_SYSTEM = """Bạn là người kiểm chứng nghiêm khắc. Bạn CHỈ dựa vào NGUỒN được đưa, \
không dùng hiểu biết riêng, kể cả khi bạn nghĩ câu đó đúng ngoài đời.

Với MỖI câu được đánh số:
1. bang_chung: chép nguyên văn câu hoặc cụm trong NGUỒN nói về cùng việc đó; \
không có thì để "".
2. ly_do: so sánh RIÊNG câu này với bằng chứng, chỉ ra từ nào khớp, từ nào khác. Viết bằng \
lời của bạn cho từng câu, không lặp lại lý do của câu khác.
3. ket_luan, chọn một:
   - dung_nguon: mọi điều câu nói đều có trong nguồn với cùng nghĩa. Câu nói ít hơn nguồn \
(bỏ bớt chi tiết) hay diễn đạt khác vẫn là dung_nguon.
   - them_ngoai_nguon: câu có thêm sự việc, chi tiết, nguyên nhân, kết quả, so sánh, lời \
bình hay suy đoán mà nguồn không nói.
   - trai_nguon: câu nói khác hoặc ngược với nguồn: sai người, sai việc, sai thời gian, sai \
nơi chốn, sai quan hệ nguyên nhân – kết quả, hoặc đổi nghĩa một từ quan trọng.
Câu hỏi cũng phải kiểm: xét điều câu hỏi ngầm coi là đúng ("Vì sao A thắng?" ngầm nói A \
thắng; "A đã làm gì sau đó?" ngầm nói có chuyện sau đó). Điều ngầm coi là đúng phải có trong \
nguồn với cùng nghĩa. Câu hỏi chỉ gợi tò mò, không ngầm nói điều cụ thể nào thì là dung_nguon.
Trả về đủ mọi câu, đúng số thứ tự."""


# Sentences per judge call. All at once, the 8B model missed a wrong sentence it caught in a
# batch of 4 (which was also fastest: 34 s vs 44 s for 12 sentences, measured 2026-12-09).
SOURCE_CHECK_BATCH = 4


def source_check_prompt(sentences: list[str], source: str) -> str:
    numbered = "\n".join(f"{i}. {s}" for i, s in enumerate(sentences, start=1))
    return f"NGUỒN:\n{source.strip()}\n\nCÁC CÂU CẦN KIỂM:\n{numbered}"


def parse_verdicts(raw: str, count: int) -> list[grounding.SentenceVerdict]:
    """Model JSON -> verdicts (0-based). Unknown ids and labels are dropped, never guessed."""
    try:
        items = json.loads(raw).get("items", [])
    except (json.JSONDecodeError, AttributeError):
        return []
    out = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        verdict = _VERDICT_LABELS.get(str(item.get("ket_luan", "")))
        try:
            index = int(item.get("id", 0)) - 1
        except (TypeError, ValueError):
            continue
        if verdict and 0 <= index < count:
            out.append(
                grounding.SentenceVerdict(
                    index,
                    verdict,
                    str(item.get("ly_do", "")).strip(),
                    str(item.get("bang_chung", "")).strip(),
                )
            )
    return out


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

    def _chat(
        self,
        messages: list[dict[str, str]],
        schema: dict[str, Any] | None = None,
        temperature: float = DEFAULT_TEMPERATURE,
        num_ctx: int | None = None,
    ) -> str:
        options: dict[str, Any] = {"temperature": temperature}
        if num_ctx:
            options["num_ctx"] = num_ctx
        data = self._post(
            "/api/chat",
            {
                "model": self.model,
                "messages": messages,
                "format": schema or SCRIPT_SCHEMA,
                "think": False,
                "stream": False,
                "options": options,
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
            [
                {"role": "system", "content": system},
                *example_turns(request, template),
                {"role": "user", "content": user},
            ],
            script_schema(template, request),
            temperature(template),
            SOURCE_NUM_CTX if request.source else None,
        )
        return parse_script(content)

    def revise_script(
        self, request: VideoRequest, template: dict, script: Script, problems: list[str]
    ) -> Script:
        system, user = build_prompt(request, template)
        schema = script_schema(template, request)
        previous = json.dumps(script_payload(script, uses_sentences(schema)), ensure_ascii=False)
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
                *example_turns(request, template),
                {"role": "user", "content": user},
                {"role": "assistant", "content": previous},
                {"role": "user", "content": fix},
            ],
            schema,
            temperature(template),
            SOURCE_NUM_CTX if request.source else None,
        )
        return parse_script(content)

    def check_against_source(
        self, sentences: list[str], source: str
    ) -> list[grounding.SentenceVerdict]:
        """S.5: judge each sentence against the source (temperature 0, own system prompt)."""
        verdicts = []
        for start in range(0, len(sentences), SOURCE_CHECK_BATCH):
            part = sentences[start : start + SOURCE_CHECK_BATCH]
            content = self._chat(
                [
                    {"role": "system", "content": SOURCE_CHECK_SYSTEM},
                    {"role": "user", "content": source_check_prompt(part, source)},
                ],
                SOURCE_CHECK_SCHEMA,
                0.0,
                SOURCE_NUM_CTX,
            )
            verdicts += [
                replace(v, index=v.index + start) for v in parse_verdicts(content, len(part))
            ]
        return verdicts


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
