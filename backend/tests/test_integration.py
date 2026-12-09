"""Integration tests against real local services. Run: uv run pytest -m integration

They skip automatically when the service or model is missing, so they never fail CI.
"""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path

import pytest

from shortvid import services
from shortvid.core import storage

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]


def _ollama_models() -> list[str]:
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=2) as resp:
            return [m["name"] for m in json.loads(resp.read())["models"]]
    except Exception:  # noqa: BLE001
        return []


@pytest.mark.skipif("qwen3:8b" not in _ollama_models(), reason="Ollama + qwen3:8b not available")
def test_real_script_passes_checks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(storage.ENV_DATA_DIR, str(tmp_path))
    ws = services.Workspace.open("standard", root=ROOT)
    result = services.generate_script(ws, "5 mẹo ngủ ngon cho dân văn phòng", target_seconds=45)
    assert result.check.ok, result.check.issues
    assert all(s.visual_prompt for s in result.script.scenes)


@pytest.mark.skipif("qwen3:8b" not in _ollama_models(), reason="Ollama + qwen3:8b not available")
def test_real_judge_flags_a_changed_meaning() -> None:
    """S.5: right names and numbers, wrong meaning ("chấm dứt" -> "tự chủ suốt")."""
    from shortvid.providers.llm_ollama import Qwen3_8B

    source = (
        "Năm 938, quân Nam Hán do Lưu Hoằng Tháo chỉ huy kéo vào xâm lược nước ta. Ngô Quyền "
        "cho đóng cọc gỗ bịt sắt xuống lòng sông Bạch Đằng. Khi nước triều rút, thuyền giặc đâm "
        "vào bãi cọc, bị vỡ và đắm rất nhiều. Lưu Hoằng Tháo tử trận. Chiến thắng Bạch Đằng năm "
        "938 đã chấm dứt hơn một nghìn năm Bắc thuộc."
    )
    sentences = [
        "Năm 938, quân Nam Hán do Lưu Hoằng Tháo chỉ huy kéo vào xâm lược nước ta.",
        "Chiến thắng Bạch Đằng năm 938 giúp dân tộc tự chủ suốt hơn một nghìn năm.",
    ]
    verdicts = {v.index: v for v in Qwen3_8B().check_against_source(sentences, source)}
    assert not verdicts[0].flagged and verdicts[1].flagged


@pytest.mark.skipif("qwen3:8b" not in _ollama_models(), reason="Ollama + qwen3:8b not available")
def test_real_judge_reads_what_a_question_takes_for_granted() -> None:
    """S.5: a hook question that assumes a wrong outcome is flagged; a neutral one is not."""
    from shortvid.providers.llm_ollama import Qwen3_8B

    source = (
        "Năm 40, Trưng Trắc và Trưng Nhị phất cờ khởi nghĩa ở Mê Linh, đánh đuổi thái thú Tô "
        "Định. Năm 42, nhà Hán sai Mã Viện đem quân sang đàn áp. Hai Bà Trưng chiến đấu ở Lãng "
        "Bạc, sau đó rút về Cấm Khê. Năm 43, Hai Bà Trưng hy sinh, cuộc khởi nghĩa thất bại."
    )
    sentences = [
        "Hai Bà Trưng đã đánh bại hoàn toàn quân của Mã Viện như thế nào?",
        "Năm 40, ở Mê Linh đã xảy ra chuyện gì?",
    ]
    verdicts = {v.index: v for v in Qwen3_8B().check_against_source(sentences, source)}
    assert verdicts[0].flagged and not verdicts[1].flagged


def _vieneu_installed() -> bool:
    import importlib.util

    return importlib.util.find_spec("vieneu") is not None


@pytest.mark.skipif(not _vieneu_installed(), reason="vieneu not installed (extra tts-vieneu)")
def test_real_vieneu_speaks(tmp_path: Path) -> None:
    from shortvid.providers.tts_vieneu import VieNeuV3Turbo

    tts = VieNeuV3Turbo(models_dir=storage.resolve_models_dir(ROOT))
    assert len(tts.list_voices()) >= 10
    duration = tts.synthesize("Xin chào các bạn, chúc ngủ ngon.", "vi", tmp_path / "a.wav")
    assert 1.0 < duration < 10.0


def _whisper_installed() -> bool:
    import importlib.util

    return importlib.util.find_spec("faster_whisper") is not None


@pytest.mark.skipif(
    not (_vieneu_installed() and _whisper_installed()), reason="vieneu + faster-whisper needed"
)
def test_real_whisper_aligns_tts_audio(tmp_path: Path) -> None:
    """TTS a known text, then check Whisper hears most words and timings make sense."""
    import difflib

    from shortvid.core import subtitles
    from shortvid.providers.asr_whisper import FasterWhisperSmall
    from shortvid.providers.tts_vieneu import VieNeuV3Turbo

    models = storage.resolve_models_dir(ROOT)
    text = "Tắt đèn trước khi ngủ. Điều này giúp não bộ chuyển sang trạng thái nghỉ ngơi."
    wav = tmp_path / "a.wav"
    duration = VieNeuV3Turbo(models_dir=models).synthesize(text, "vi", wav)

    asr = FasterWhisperSmall(models_dir=models)
    heard = asr.transcribe_words(wav, "vi", hint=text)
    ratio = difflib.SequenceMatcher(
        a=[subtitles.normalize(w) for w in text.split()],
        b=[subtitles.normalize(w.text) for w in heard],
    ).ratio()
    assert ratio >= 0.8, (ratio, heard)

    words = asr.align(wav, text, "vi")
    assert [w.text for w in words] == text.split()
    assert words[0].start_s < 0.5 and words[-1].end_s > duration - 1.0
    assert all(a.start_s <= b.start_s for a, b in zip(words, words[1:], strict=False))
    # sentence pause: "Điều" starts clearly after "ngủ." ends
    i = text.split().index("ngủ.")
    assert words[i + 1].start_s - words[i].end_s >= 0.05


def _comfyui_ready() -> bool:
    from shortvid.providers.image_comfyui import Flux1SchnellComfy

    try:
        Flux1SchnellComfy().check()
    except Exception:  # noqa: BLE001 - any failure means "not available"
        return False
    return True


@pytest.mark.skipif(not _comfyui_ready(), reason="ComfyUI + FLUX schnell not running")
def test_real_comfyui_flux_makes_vertical_png(tmp_path: Path) -> None:
    import struct

    from shortvid.core import visuals
    from shortvid.providers.image_comfyui import Flux1SchnellComfy

    root = Path(__file__).resolve().parents[2]
    gen = Flux1SchnellComfy(workflows_dir=root / "configs" / "workflows")
    width, height = visuals.frame_size("9:16")
    out = gen.generate(
        "a cozy bedroom at night, warm lamp light", tmp_path / "s.png", width, height, seed=1
    )
    data = out.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", data[16:24]) == (width, height)


def _ffmpeg_ready() -> bool:
    from shortvid.providers.composer_ffmpeg import FFmpegComposer

    try:
        FFmpegComposer().check()
    except Exception:  # noqa: BLE001 - any failure means "not available"
        return False
    return True


@pytest.mark.skipif(not _ffmpeg_ready(), reason="FFmpeg full build not installed")
def test_real_ffmpeg_composes_vertical_video(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json
    import subprocess
    import wave

    from shortvid import services
    from shortvid.core import storage
    from shortvid.core.contracts import Scene, Script, VideoRequest

    monkeypatch.setenv(storage.ENV_DATA_DIR, str(tmp_path / "data"))
    root = Path(__file__).resolve().parents[2]
    ws = services.Workspace.open("standard", root=root)
    job_id = ws.store.new_job(VideoRequest(idea="test"))
    scenes = [Scene(1, "Mẹo ngủ ngon số một.", "a"), Scene(2, "Tắt đèn trước khi ngủ!", "b")]
    for scene, secs in zip(scenes, (1.6, 1.4), strict=True):
        rel = f"audio/scene_{scene.index:02d}.wav"
        path = ws.store.path_in_job(job_id, rel)
        path.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(48000)
            w.writeframes(b"\x00\x00" * int(secs * 48000))
        scene.audio_path, scene.duration_s = Path(rel), secs
    ws.store.save_script(job_id, Script("T", scenes))
    ws.store.update(job_id, completed_stages=["script", "tts"])
    services.make_subtitles(ws, job_id, "estimate")
    services.make_images(ws, job_id, "placeholder")

    info = services.make_video(ws, job_id, "preview")
    out = ws.store.folder(job_id) / info["path"]
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,width,height:format=duration",
            "-of",
            "json",
            str(out),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(probe.stdout)
    video = next(s for s in data["streams"] if s["codec_type"] == "video")
    assert (video["width"], video["height"]) == (720, 1280)
    assert any(s["codec_type"] == "audio" for s in data["streams"])
    assert abs(float(data["format"]["duration"]) - 3.0) < 0.1

    # 1.7: the narration here is silence, so everything audible is the synthesised music
    def mean_volume(path: Path) -> float:
        log = subprocess.run(
            ["ffmpeg", "-hide_banner", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
            capture_output=True,
            text=True,
            check=True,
        ).stderr
        return float(log.split("mean_volume:")[1].split("dB")[0])

    assert info["music"] == "uplifting"  # default template mood
    assert mean_volume(out) > -45
    silent = services.make_video(ws, job_id, "preview", "none")
    assert silent["music"] == "none"
    assert mean_volume(ws.store.folder(job_id) / silent["path"]) < -80
