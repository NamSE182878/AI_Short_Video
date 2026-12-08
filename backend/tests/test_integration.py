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
