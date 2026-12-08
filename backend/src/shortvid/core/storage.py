"""Where user data lives, and saving/loading jobs on disk.

Layout (data dir):
    data/
      jobs/<job_id>/
        job.json        request + status + timings
        script.json     scenes produced by the LLM (+ duration_s, audio_path after TTS)
        audio/scene_XX.wav
        (later) images/, subtitles.srt, video.mp4
      tts/              free-text voice tests from the playground

The data dir is chosen in this order:
    1. env SHORTVID_DATA_DIR
    2. <project root>/data   (development checkout)
    3. per-user app folder   (packaged app: %LOCALAPPDATA%/ShortVid, ~/.local/share/shortvid)
"""

from __future__ import annotations

import json
import os
import secrets
import sys
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from shortvid.core.contracts import Scene, Script, VideoRequest

ENV_DATA_DIR = "SHORTVID_DATA_DIR"
ENV_MUSIC_LIBRARY_DIR = "SHORTVID_MUSIC_LIBRARY"
ENV_MODELS_DIR = "SHORTVID_MODELS_DIR"


def user_data_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        return base / "ShortVid"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "ShortVid"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "shortvid"


def resolve_data_dir(project_root: Path | None = None) -> Path:
    if env := os.environ.get(ENV_DATA_DIR):
        return Path(env).expanduser().resolve()
    if project_root is not None:
        return project_root / "data"
    return user_data_dir()


def resolve_music_library_dir(data_dir: Path) -> Path:
    """The user's licensed music folder (roadmap 1.13): env SHORTVID_MUSIC_LIBRARY, else
    <data dir>/music-library."""
    if env := os.environ.get(ENV_MUSIC_LIBRARY_DIR):
        return Path(env).expanduser().resolve()
    return data_dir / "music-library"


def resolve_models_dir(project_root: Path | None = None) -> Path:
    """Where downloaded model weights live (multi-GB, never inside a job or the repo index).

    Order: env SHORTVID_MODELS_DIR, <project root>/models (dev), <user app folder>/models.
    """
    if env := os.environ.get(ENV_MODELS_DIR):
        return Path(env).expanduser().resolve()
    if project_root is not None:
        return project_root / "models"
    return user_data_dir() / "models"


def script_to_dict(script: Script) -> dict[str, Any]:
    return {
        "title": script.title,
        "scenes": [
            {k: (v.as_posix() if isinstance(v, Path) else v) for k, v in asdict(s).items()}
            for s in script.scenes
        ],
    }


def script_from_dict(data: dict[str, Any]) -> Script:
    scenes = []
    for s in data["scenes"]:
        scenes.append(
            Scene(
                index=int(s["index"]),
                narration=s["narration"],
                visual_prompt=s["visual_prompt"],
                duration_s=s.get("duration_s"),
                audio_path=Path(s["audio_path"]) if s.get("audio_path") else None,
                visual_path=Path(s["visual_path"]) if s.get("visual_path") else None,
            )
        )
    return Script(title=data["title"], scenes=scenes)


def write_json(path: Path, data: Any, retries: int = 20) -> None:
    """Atomic write (temp file + rename). On Windows the rename fails while another thread or
    process (e.g. the API polling a running job) has the file open, so retry briefly."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    for attempt in range(retries):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if attempt == retries - 1:
                raise
            time.sleep(0.05)


class JobStore:
    """Jobs as folders under <data dir>/jobs. Later replaced/augmented by a DB (roadmap 2.3)."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.jobs_dir = data_dir / "jobs"

    def new_job(self, request: VideoRequest, extra: dict[str, Any] | None = None) -> str:
        job_id = f"{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(3)}"
        folder = self.jobs_dir / job_id
        folder.mkdir(parents=True, exist_ok=False)
        write_json(
            folder / "job.json",
            {
                "job_id": job_id,
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "status": "created",
                "request": asdict(request),
                **(extra or {}),
            },
        )
        return job_id

    def folder(self, job_id: str) -> Path:
        folder = (self.jobs_dir / job_id).resolve()
        if folder.parent != self.jobs_dir.resolve() or not folder.is_dir():
            raise FileNotFoundError(f"job not found: {job_id}")
        return folder

    def update(self, job_id: str, **fields: Any) -> dict[str, Any]:
        path = self.folder(job_id) / "job.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data.update(fields)
        write_json(path, data)
        return data

    def path_in_job(self, job_id: str, relative: str) -> Path:
        """Resolve a path inside a job folder; refuses anything that escapes it."""
        folder = self.folder(job_id)
        path = (folder / relative).resolve()
        if folder not in path.parents and path != folder:
            raise ValueError(f"path escapes job folder: {relative}")
        return path

    def save_script(self, job_id: str, script: Script) -> Path:
        path = self.folder(job_id) / "script.json"
        write_json(path, script_to_dict(script))
        return path

    def load_script(self, job_id: str) -> Script | None:
        path = self.folder(job_id) / "script.json"
        if not path.is_file():
            return None
        return script_from_dict(json.loads(path.read_text(encoding="utf-8")))

    def get(self, job_id: str) -> dict[str, Any]:
        return json.loads((self.folder(job_id) / "job.json").read_text(encoding="utf-8"))

    def list(self, limit: int = 50) -> list[dict[str, Any]]:
        if not self.jobs_dir.is_dir():
            return []
        out = []
        for folder in sorted(self.jobs_dir.iterdir(), reverse=True):
            meta = folder / "job.json"
            if meta.is_file():
                out.append(json.loads(meta.read_text(encoding="utf-8")))
            if len(out) >= limit:
                break
        return out
