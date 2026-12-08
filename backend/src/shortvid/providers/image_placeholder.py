"""Placeholder images without any model: a soft vertical gradient whose colour comes from the
prompt. Lets the owner test later steps (video composer) when ComfyUI is not running.
Pure stdlib PNG writer.
"""

from __future__ import annotations

import colorsys
import hashlib
import struct
import zlib
from pathlib import Path
from typing import ClassVar

from shortvid.core.providers import ProviderInfo, ProviderKind
from shortvid.core.registry import register


def _chunk(kind: bytes, data: bytes) -> bytes:
    body = kind + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)


def write_gradient_png(
    path: Path, width: int, height: int, top: tuple[int, int, int], bottom: tuple[int, int, int]
) -> Path:
    rows = []
    for y in range(height):
        t = y / max(height - 1, 1)
        pixel = bytes(round(a + (b - a) * t) for a, b in zip(top, bottom, strict=True))
        rows.append(b"\x00" + pixel * width)
    raw = b"".join(rows)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(raw, 6))
        + _chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)
    return path


def colours_for(prompt: str, seed: int) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    digest = hashlib.sha256(f"{prompt}|{seed}".encode()).digest()
    hue = digest[0] / 255

    def rgb(h: float, lightness: float) -> tuple[int, int, int]:
        r, g, b = colorsys.hls_to_rgb(h % 1.0, lightness, 0.45)
        return round(r * 255), round(g * 255), round(b * 255)

    return rgb(hue, 0.42), rgb(hue + 0.12, 0.16)


@register
class PlaceholderImage:
    info: ClassVar[ProviderInfo] = ProviderInfo(
        ProviderKind.IMAGE, "image-placeholder", license_id="shortvid-builtin"
    )
    megapixels = 1.0

    def check(self) -> None:
        return None

    def generate(
        self,
        prompt: str,
        out_path: Path,
        width: int,
        height: int,
        negative: str = "",
        seed: int = 0,
    ) -> Path:
        top, bottom = colours_for(prompt, seed)
        return write_gradient_png(out_path, width, height, top, bottom)
