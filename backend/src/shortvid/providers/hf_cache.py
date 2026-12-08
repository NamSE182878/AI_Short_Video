"""Shared Hugging Face download settings for adapters that fetch weights from the Hub."""

from __future__ import annotations

import os
from pathlib import Path


def configure_hf_cache(models_dir: Path | None) -> None:
    """Keep downloads inside our models dir; must run before importing huggingface_hub users."""
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    if models_dir is not None:
        os.environ.setdefault("HF_HUB_CACHE", str(models_dir / "huggingface" / "hub"))
