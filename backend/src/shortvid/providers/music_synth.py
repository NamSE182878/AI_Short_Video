"""Background music made by our own code: FFmpeg synthesises soft chord pads (+ an optional
plucked arpeggio) from math expressions — no samples, no recordings, no third-party music.

Output rights are ours (registry `music-synth-builtin`), so there is no Content ID risk. The sound
is deliberately simple: a calm bed under the narration, not a song.
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from shortvid.core.providers import MusicUnavailableError, ProviderInfo, ProviderKind
from shortvid.core.registry import register
from shortvid.providers.composer_ffmpeg import ENV_FFMPEG, INSTALL_HINT

SYNTH_RATE = 22050  # pads are low-pitched; synthesise at half rate, resample to 48 kHz


@dataclass(frozen=True)
class Mood:
    id: str
    label: str  # Vietnamese, shown in the UI
    chords: tuple[tuple[int, ...], ...]  # MIDI notes; first note = bass
    chord_s: float  # seconds per chord
    arp_s: float = 0.0  # seconds per arpeggio note, 0 = no arpeggio
    cutoff_hz: int = 2000  # low-pass: lower = softer/darker


MOODS: dict[str, Mood] = {
    m.id: m
    for m in (
        # I - vi - IV - V in C, slow and warm
        Mood(
            "calm",
            "Nhẹ nhàng",
            ((36, 60, 64, 67, 71), (45, 57, 60, 64, 67), (41, 57, 60, 65, 69), (43, 59, 62, 67)),
            chord_s=5.0,
            cutoff_hz=1500,
        ),
        # I - V - vi - IV in G with an eighth-note arpeggio (~90 bpm)
        Mood(
            "uplifting",
            "Tươi sáng",
            ((43, 59, 62, 67), (38, 57, 62, 66), (40, 59, 64, 67), (36, 60, 64, 67)),
            chord_s=2.667,
            arp_s=0.333,
            cutoff_hz=2600,
        ),
        # i - VI - III - VII in A minor, faster pulse (~120 bpm)
        Mood(
            "energetic",
            "Sôi động",
            ((45, 57, 60, 64), (41, 57, 60, 65), (36, 55, 60, 64), (43, 55, 59, 62)),
            chord_s=2.0,
            arp_s=0.25,
            cutoff_hz=3200,
        ),
        # i - VI - III - VII in D minor, slow with a sparse arpeggio
        Mood(
            "emotional",
            "Sâu lắng",
            ((38, 57, 62, 65), (34, 58, 62, 65), (41, 57, 60, 65), (36, 55, 60, 64)),
            chord_s=4.0,
            arp_s=0.5,
            cutoff_hz=1800,
        ),
    )
}
ALIASES = {
    "chill": "calm",
    "relax": "calm",
    "relaxing": "calm",
    "happy": "uplifting",
    "inspiring": "uplifting",
    "motivational": "uplifting",
    "upbeat": "energetic",
    "sad": "emotional",
    "dramatic": "emotional",
}
DEFAULT_MOOD = "calm"


def resolve_mood(mood: str | None) -> Mood:
    key = (mood or DEFAULT_MOOD).strip().lower()
    return MOODS.get(ALIASES.get(key, key), MOODS[DEFAULT_MOOD])


def hz(midi: int) -> float:
    return round(440.0 * 2 ** ((midi - 69) / 12), 3)


def _sin(freq: float) -> str:
    return f"sin({2 * math.pi * freq:.4f}*t)"


def expression(mood: Mood) -> str:
    """aevalsrc expression (mono). Chords blend with smooth periodic weights, so the frequency of
    every sine stays constant (no phase jumps = no clicks) and the progression loops forever.

    FFmpeg has only 10 variables (st/ld 0..9): 0 = cycle angle, 1-4 = chord weights,
    9 = weight sum, 5-8 = arpeggio (time in step, chord index, note index, frequency)."""
    n = len(mood.chords)
    if not 1 <= n <= 4:
        raise ValueError("a mood needs 1-4 chords")
    cycle = n * mood.chord_s
    parts = [f"st(0,2*PI*t/{cycle})"]
    for k in range(n):
        centre = 2 * math.pi * (k + 0.5) / n
        parts.append(f"st({k + 1},pow((1+cos(ld(0)-{centre:.4f}))/2,8))")
    weights = "+".join(f"ld({k + 1})" for k in range(n))
    parts.append(f"st(9,{weights})")
    pad_terms = []
    for k, chord in enumerate(mood.chords):
        bass, notes = chord[0], chord[1:]
        voices = [f"0.6*{_sin(hz(bass))}"]
        for note in notes:  # two slightly detuned sines per note = soft chorus
            voices += [f"0.5*{_sin(hz(note))}", f"0.5*{_sin(hz(note) * 1.004)}"]
        # if() is lazy in FFmpeg: chords with ~zero weight cost nothing
        pad_terms.append(f"if(gt(ld({k + 1}),0.002),ld({k + 1})*({'+'.join(voices)}),0)")
    pad = f"({'+'.join(pad_terms)})/ld(9)/{len(mood.chords[0]) + 2}"
    if not mood.arp_s:
        return ";".join(parts) + ";" + pad
    # plucked arpeggio: one note per step from the current chord, an octave up
    parts.append(f"st(5,mod(t,{mood.arp_s}))")
    parts.append(f"st(6,floor(mod(t,{cycle})/{mood.chord_s}))")
    parts.append(f"st(7,mod(floor(t/{mood.arp_s}),3))")
    choose = "0"
    for k in reversed(range(n)):
        notes = mood.chords[k][1:4]
        per_chord = "0"
        for j in reversed(range(len(notes))):
            per_chord = f"if(eq(ld(7),{j}),{hz(notes[j] + 12)},{per_chord})"
        choose = f"if(eq(ld(6),{k}),{per_chord},{choose})"
    parts.append(f"st(8,{choose})")
    env = f"exp(-5*ld(5)/{mood.arp_s})*(1-exp(-300*ld(5)))"
    arp = f"0.22*{env}*sin(2*PI*ld(8)*t)"
    return ";".join(parts) + f";{pad}+{arp}"


def ffmpeg_binary() -> str:
    return os.environ.get(ENV_FFMPEG) or shutil.which("ffmpeg") or ""


def command(binary: str, mood: Mood, duration_s: float, out_path: Path) -> list[str]:
    seconds = round(duration_s, 2)
    fade_out = max(seconds - 2.0, 0.0)
    post = (
        f"lowpass=f={mood.cutoff_hz},"
        "aecho=0.8:0.6:70|140:0.25|0.15,"
        f"aresample=48000,afade=t=in:d=1.5,afade=t=out:st={fade_out}:d=2,"
        "volume=0.9,alimiter=limit=0.9,pan=stereo|c0=c0|c1=c0"
    )
    return [
        binary,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"aevalsrc=exprs='{expression(mood)}':s={SYNTH_RATE}:d={seconds}",
        "-af",
        post,
        "-c:a",
        "pcm_s16le",
        str(out_path),
    ]


@register
class SynthMusic:
    info: ClassVar[ProviderInfo] = ProviderInfo(
        ProviderKind.MUSIC, "music-synth-builtin", license_id="music-synth-builtin"
    )

    def __init__(self, binary: str | None = None, timeout_s: float = 600.0) -> None:
        self.binary = binary or ffmpeg_binary()
        self.timeout_s = timeout_s

    def moods(self) -> list[tuple[str, str]]:
        return [(m.id, m.label) for m in MOODS.values()]

    def check(self) -> None:
        if not self.binary or not Path(self.binary).exists() and not shutil.which(self.binary):
            raise MusicUnavailableError(f"chưa có FFmpeg để tạo nhạc. Cài bằng: {INSTALL_HINT}")

    def pick(self, mood: str, min_duration_s: float, out_path: Path) -> Path:
        self.check()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        cmd = command(self.binary, resolve_mood(mood), min_duration_s, out_path)
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout_s,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"tạo nhạc quá {self.timeout_s:.0f} giây") from exc
        if result.returncode != 0 or not out_path.is_file():
            tail = (result.stderr or "").strip()[-1500:]
            raise RuntimeError(f"FFmpeg tạo nhạc lỗi (mã {result.returncode}): {tail}")
        return out_path
