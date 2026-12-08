"""Scene images (roadmap 1.5): frame size, prompt and seed rules. Stdlib only."""

from __future__ import annotations

import hashlib
import math
import unicodedata

DEFAULT_MEGAPIXELS = 1.0


def parse_aspect(aspect_ratio: str) -> tuple[int, int]:
    """'9:16' -> (9, 16)."""
    try:
        w, h = (int(part) for part in aspect_ratio.split(":"))
    except ValueError as exc:
        raise ValueError(f"tỉ lệ khung không hợp lệ: {aspect_ratio!r} (ví dụ 9:16)") from exc
    if w <= 0 or h <= 0:
        raise ValueError(f"tỉ lệ khung không hợp lệ: {aspect_ratio!r}")
    return w, h


def frame_size(
    aspect_ratio: str = "9:16", megapixels: float = DEFAULT_MEGAPIXELS, multiple: int = 64
) -> tuple[int, int]:
    """Width/height near `megapixels` with the given aspect, both a multiple of `multiple`
    (diffusion models need multiples of 8/64). 9:16 at 1 MP -> 768x1344."""
    aw, ah = parse_aspect(aspect_ratio)
    pixels = megapixels * 1_000_000
    width = math.sqrt(pixels * aw / ah)
    height = width * ah / aw
    return (
        max(multiple, round(width / multiple) * multiple),
        max(multiple, round(height / multiple) * multiple),
    )


def ascii_fold(text: str) -> str:
    """Drop Vietnamese diacritics ("Bạch Đằng" -> "Bach Dang"): image models read English
    prompts and tend to paint accented words as garbled text (roadmap Q.2)."""
    text = text.replace("đ", "d").replace("Đ", "D")
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def build_prompt(visual_prompt: str, style: str = "") -> str:
    """Scene description first (most weight), then the template's visual style."""
    parts = [ascii_fold(p).strip().rstrip(",.") for p in (visual_prompt, style) if p and p.strip()]
    return ", ".join(parts)


def scene_seed(job_id: str, scene_index: int, variant: int = 0) -> int:
    """Stable seed per job/scene so a rerun gives the same image; variant>0 = 'tạo lại'."""
    digest = hashlib.sha256(f"{job_id}:{scene_index}:{variant}".encode()).digest()
    return int.from_bytes(digest[:4], "big")
