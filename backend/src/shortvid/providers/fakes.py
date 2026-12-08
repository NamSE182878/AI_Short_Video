"""Stand-in providers for the `ci` profile (roadmap 1.10): the whole pipeline runs with no model,
no GPU and no network, so the end-to-end tests are fast and deterministic in CI.

They make real files of the right shape (a script that passes the checks, audible WAV narration
with the right length), so every later step — subtitles, images, music, FFmpeg — runs for real.
Output is test content only (registry `fake-llm`, `fake-tts`: not for publishing).
"""

from __future__ import annotations

import hashlib
import math
import struct
import wave
from pathlib import Path
from typing import ClassVar

from shortvid.core import script_check
from shortvid.core.contracts import Scene, Script, VideoRequest
from shortvid.core.providers import ProviderInfo, ProviderKind, VoiceInfo
from shortvid.core.registry import register

# Plain Vietnamese sentences (each well under the 20-word limit of the script check).
SENTENCES = (
    "Đây là một mẹo nhỏ nhưng rất hữu ích cho mỗi ngày.",
    "Bạn chỉ cần làm đều đặn trong vài tuần là thấy khác biệt.",
    "Hãy bắt đầu thật chậm và đừng ép bản thân quá sức.",
    "Ghi chú lại kết quả để biết mình đã tiến bộ thế nào.",
    "Rủ thêm bạn bè cùng làm sẽ vui và dễ duy trì hơn.",
    "Nếu lỡ quên một hôm thì ngày mai làm tiếp là được.",
)
VISUALS = (
    "a calm morning in a bright vietnamese apartment",
    "a person writing in a notebook at a wooden desk",
    "friends walking together in a green park",
    "a cup of tea on a sunny window sill",
    "a city street in hanoi at sunrise",
)


@register
class FakeScriptWriter:
    """Deterministic script sized to the requested length (~3.8 words/second in Vietnamese)."""

    info: ClassVar[ProviderInfo] = ProviderInfo(ProviderKind.LLM, "fake-llm", license_id="fake-llm")
    model = "fake"  # no Ollama model behind it
    test_only = True

    def write_script(self, request: VideoRequest, template: dict) -> Script:
        lo, hi = template.get("scene_count", [3, 6])
        target_words = round(request.target_seconds * script_check.words_per_second("vi"))
        n = max(lo, min(hi, round(request.target_seconds / 6)))
        per_scene = max(6, round(target_words / n))
        scenes = []
        k = 0  # sentence counter across scenes
        for i in range(n):
            words: list[str] = []
            if i == 0:  # the opening sentence names the idea and is never cut
                words += f"Hôm nay mình nói về {request.idea.strip().rstrip('.')}.".split()
            keep = max(per_scene, len(words))
            while len(words) < keep:
                # numbered so no sentence repeats (templates may forbid repeats, Q.2)
                words += f"Ý {k + 1}: {SENTENCES[k % len(SENTENCES)]}".split()
                k += 1
            text = " ".join(words[:keep]).rstrip(".,") + "."
            scenes.append(Scene(i + 1, text, VISUALS[i % len(VISUALS)]))
        return Script(title=request.idea.strip()[:60] or "Video thử", scenes=scenes)

    def revise_script(
        self, request: VideoRequest, template: dict, script: Script, problems: list[str]
    ) -> Script:
        return self.write_script(request, template)


def write_speech_wav(path: Path, text: str, rate: int = 24000) -> float:
    """Soft tone 'syllables', one per word, at the Vietnamese speaking rate. Returns seconds."""
    words = text.split()
    word_s = 1 / script_check.words_per_second("vi")
    seed = int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:6], 16)
    frames = bytearray()
    for k, _word in enumerate(words):
        freq = 180 + (seed + 37 * k) % 120  # a voice-like pitch that moves a little
        n = int(word_s * rate)
        voiced = int(n * 0.75)  # short pause between words
        for t in range(n):
            if t < voiced:
                env = math.sin(math.pi * t / voiced)
                sample = 0.35 * env * math.sin(2 * math.pi * freq * t / rate)
            else:
                sample = 0.0
            frames += struct.pack("<h", int(sample * 32767))
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(frames))
    return round(len(frames) / 2 / rate, 3)


@register
class FakeSpeech:
    info: ClassVar[ProviderInfo] = ProviderInfo(ProviderKind.TTS, "fake-tts", license_id="fake-tts")
    test_only = True

    def __init__(self, models_dir: Path | None = None) -> None:
        self.models_dir = models_dir

    def list_voices(self) -> list[VoiceInfo]:
        return [VoiceInfo("Giọng thử", "Giọng thử (âm báo, không phải người đọc)", featured=True)]

    def synthesize(
        self, text: str, language: str, out_path: Path, voice: str | None = None
    ) -> float:
        return write_speech_wav(out_path, text)
