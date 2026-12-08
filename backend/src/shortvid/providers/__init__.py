"""Provider adapters. One module per model/service; each registers itself via
shortvid.core.registry.register and must have an entry in registry/licenses.toml.
Use the /add-provider skill to add one."""

import importlib

_MODULES = [
    "llm_ollama",
    "tts_vieneu",
    "asr_whisper",
    "asr_estimate",
    "image_comfyui",
    "image_placeholder",
    "composer_ffmpeg",
    "music_synth",
    "music_library",
    "fakes",
]
_loaded = False


def load_all() -> None:
    """Import every adapter module so it registers itself (idempotent)."""
    global _loaded
    if _loaded:
        return
    for name in _MODULES:
        importlib.import_module(f"{__name__}.{name}")
    _loaded = True
