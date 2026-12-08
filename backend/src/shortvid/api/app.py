"""HTTP API + playground pages. Run: `uv run shortvid serve` then open http://127.0.0.1:8000."""

from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from shortvid import __version__, services
from shortvid.core import script_check, storage
from shortvid.providers.llm_ollama import DEFAULT_HOST, OllamaError

STATIC_DIR = Path(__file__).parent / "static"


class ScriptIn(BaseModel):
    idea: str = Field(min_length=3, max_length=2000)
    template: str = "default"
    target_seconds: int | None = Field(default=None, ge=10, le=180)
    llm: str | None = None


def create_app(ws: services.Workspace | None = None) -> FastAPI:
    ws = ws or services.Workspace.open()
    app = FastAPI(title="ShortVid API", version=__version__)

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    def ollama_status() -> dict:
        host = (os.environ.get("OLLAMA_HOST") or DEFAULT_HOST).rstrip("/")
        if not host.startswith("http"):
            host = f"http://{host}"
        try:
            with urllib.request.urlopen(f"{host}/api/tags", timeout=2) as resp:
                tags = json.loads(resp.read().decode("utf-8"))
            return {"ok": True, "models": [m["name"] for m in tags.get("models", [])]}
        except Exception as exc:  # noqa: BLE001 - health check reports any failure
            return {"ok": False, "models": [], "error": str(exc)}

    @app.get("/api/health")
    def health() -> dict:
        return {
            "version": __version__,
            "profile": ws.profile.name,
            "data_dir": str(ws.data_dir),
            "ollama": ollama_status(),
        }

    @app.get("/api/options")
    def options() -> dict:
        installed = set(ollama_status()["models"])
        return {
            "templates": ws.templates(),
            "llm_models": [
                {"id": m["id"], "installed": m["model"] in installed} for m in ws.llm_models()
            ],
            "default_llm": ws.profile.providers.get("llm"),
        }

    @app.post("/api/script")
    def create_script(body: ScriptIn) -> dict:
        try:
            result = services.generate_script(
                ws, body.idea, body.template, body.target_seconds, body.llm
            )
        except FileNotFoundError as exc:
            raise HTTPException(404, str(exc)) from exc
        except (OllamaError, script_check.ScriptFormatError, LookupError, ValueError) as exc:
            raise HTTPException(502, str(exc)) from exc
        return {
            "job_id": result.job_id,
            "script": storage.script_to_dict(result.script),
            "stats": result.stats,
            "check": result.check.to_dict(),
            "attempts": result.attempts,
        }

    @app.get("/api/jobs")
    def list_jobs() -> list[dict]:
        return ws.store.list()

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str) -> dict:
        try:
            job = ws.store.get(job_id)
            script = ws.store.load_script(job_id)
        except FileNotFoundError as exc:
            raise HTTPException(404, str(exc)) from exc
        job["script"] = storage.script_to_dict(script) if script else None
        return job

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app
