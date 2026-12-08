"""Start the local ComfyUI server (installed by the owner in tools/ComfyUI, own venv).

Dev helper only: ComfyUI is GPL-3.0 and runs as a separate process; we never import it.
Listens on 127.0.0.1 only (ComfyUI has no authentication).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ENV_COMFYUI_DIR = "SHORTVID_COMFYUI_DIR"


def comfyui_dir(project_root: Path) -> Path:
    env = os.environ.get(ENV_COMFYUI_DIR)
    return Path(env) if env else project_root / "tools" / "ComfyUI"


def venv_python(folder: Path) -> Path:
    win = folder / ".venv" / "Scripts" / "python.exe"
    return win if win.is_file() else folder / ".venv" / "bin" / "python"


def command(folder: Path, port: int = 8188) -> list[str]:
    return [
        str(venv_python(folder)),
        "main.py",
        "--listen",
        "127.0.0.1",
        "--port",
        str(port),
        "--disable-auto-launch",
    ]


def run(project_root: Path, port: int = 8188) -> int:
    folder = comfyui_dir(project_root)
    python = venv_python(folder)
    if not (folder / "main.py").is_file() or not python.is_file():
        print(
            f"ComfyUI not found in {folder} (needs main.py and .venv). "
            f"Set {ENV_COMFYUI_DIR} or see docs/ROADMAP.md 1.5.",
            file=sys.stderr,
        )
        return 1
    print(f"ComfyUI: http://127.0.0.1:{port}  (Ctrl+C to stop)")
    return subprocess.call(command(folder, port), cwd=folder)
