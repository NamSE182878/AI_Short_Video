"""HTTP API + playground pages. Run: `uv run shortvid serve` then open http://127.0.0.1:8000."""

from __future__ import annotations

import json
import os
import threading
import urllib.request
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from shortvid import __version__, services
from shortvid.core import music_library, rights, script_check, storage
from shortvid.core.providers import (
    ComposerUnavailableError,
    ImageUnavailableError,
    MusicUnavailableError,
    ProviderKind,
)
from shortvid.core.sensitive import SensitiveTopicError
from shortvid.providers.asr_whisper import ASRUnavailableError
from shortvid.providers.llm_ollama import DEFAULT_HOST, OllamaError
from shortvid.providers.tts_vieneu import TTSUnavailableError

STATIC_DIR = Path(__file__).parent / "static"


class TTSIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    voice: str | None = None


class JobTTSIn(BaseModel):
    voice: str | None = None
    force: bool = False


class SubtitlesIn(BaseModel):
    method: Literal["auto", "whisper", "estimate"] = "auto"


class ImagesIn(BaseModel):
    method: Literal["auto", "ai", "placeholder"] = "auto"
    scenes: list[int] | None = None
    regenerate: bool = False
    force: bool = False


class VideoIn(BaseModel):
    quality: Literal["preview", "final"] = "final"
    music: str | None = Field(default=None, max_length=40)  # mood id, "none", or None = keep
    music_source: Literal["synth", "library"] | None = None  # None = keep the job's choice


class MusicIn(BaseModel):
    mood: str | None = Field(default=None, max_length=40)
    force: bool = False  # library: pick another track
    source: Literal["synth", "library"] | None = None


# the 6000-character limit (core.grounding) is checked with a Vietnamese message; this only
# stops absurd payloads
MAX_SOURCE_INPUT = 20000


class MakeIn(BaseModel):
    idea: str = Field(min_length=3, max_length=2000)
    template: str = "default"
    target_seconds: int | None = Field(default=None, ge=10, le=180)
    llm: str | None = None
    voice: str | None = None
    images: Literal["auto", "ai", "placeholder"] = "auto"
    quality: Literal["preview", "final"] = "final"
    music: str | None = Field(default=None, max_length=40)
    music_source: Literal["synth", "library"] | None = None
    source: str = Field(default="", max_length=MAX_SOURCE_INPUT)  # S.3


class ScriptIn(BaseModel):
    idea: str = Field(min_length=3, max_length=2000)
    template: str = "default"
    target_seconds: int | None = Field(default=None, ge=10, le=180)
    llm: str | None = None
    source: str = Field(default="", max_length=MAX_SOURCE_INPUT)  # S.3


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
                ws, body.idea, body.template, body.target_seconds, body.llm, source=body.source
            )
        except SensitiveTopicError as exc:
            raise HTTPException(422, str(exc)) from exc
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
            return job_view(job_id)
        except FileNotFoundError as exc:
            raise HTTPException(404, str(exc)) from exc

    # ------------------------------------------------------------ text to speech (1.3)

    def media_url(path: Path) -> str:
        return "/media/" + path.resolve().relative_to(ws.data_dir.resolve()).as_posix()

    def job_view(job_id: str) -> dict:
        job = ws.store.get(job_id)
        script = ws.store.load_script(job_id)
        data = storage.script_to_dict(script) if script else None
        if data:
            folder = ws.store.folder(job_id)
            for scene in data["scenes"]:
                if scene.get("audio_path"):
                    scene["audio_url"] = media_url(folder / scene["audio_path"])
            data["total_duration_s"] = script.total_duration_s
        job["script"] = data
        folder = ws.store.folder(job_id)
        subs = services.load_subtitles(ws, job_id)
        if subs is not None:
            subs["srt_url"] = media_url(folder / "subtitles.srt")
            subs["audio_url"] = media_url(folder / "audio" / "full.wav")
            subs["stale"] = "subtitles" not in job.get("completed_stages", [])
        job["subtitles_data"] = subs
        images = services.load_images(ws, job_id)
        if images is not None and data:
            for scene in data["scenes"]:
                item = images.get("scenes", {}).get(str(scene["index"]))
                path = folder / item["file"] if item else None
                if path and path.is_file():
                    # ?v=<mtime> busts the browser cache whenever the file is rewritten
                    # (an AI image can replace a placeholder with the same seed).
                    scene["image_url"] = f"{media_url(path)}?v={path.stat().st_mtime_ns}"
                    scene["image"] = item
        job["images_data"] = images
        videos = services.video_status(ws, job_id)
        for item in videos.values():
            item["url"] = f"{media_url(folder / item['path'])}?v={item['mtime_ns']}"
        job["video_data"] = videos or None
        music = dict(job.get("music") or {})
        if music.get("file") and (folder / music["file"]).is_file():
            path = folder / music["file"]
            music["url"] = f"{media_url(path)}?v={path.stat().st_mtime_ns}"
        settings = services.music_settings(ws, job_id)
        music["selected"], music["selected_source"] = settings["mood"], settings["source"]
        job["music_data"] = music
        run = job.get("run")
        if run and run.get("state") == "running" and app.state.make_job != job_id:
            run["state"] = "interrupted"
        return job

    @app.get("/api/tts/voices")
    def tts_voices() -> dict:
        tts_id = ws.profile.providers.get(ProviderKind.TTS)
        try:
            voices = services.list_voices(ws)
        except TTSUnavailableError as exc:
            raise HTTPException(503, str(exc)) from exc
        return {
            "provider": tts_id,
            "rights": ws.rights(tts_id) if tts_id else None,
            "voices": [{"id": v.id, "label": v.label, "featured": v.featured} for v in voices],
        }

    @app.post("/api/tts")
    def tts(body: TTSIn) -> dict:
        try:
            result = services.synthesize_text(ws, body.text, body.voice)
        except TTSUnavailableError as exc:
            raise HTTPException(503, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {
            "url": media_url(result.path),
            "duration_s": result.duration_s,
            "elapsed_s": result.elapsed_s,
            "voice": result.voice,
        }

    @app.post("/api/jobs/{job_id}/tts")
    def job_tts(job_id: str, body: JobTTSIn) -> dict:
        try:
            services.synthesize_job(ws, job_id, body.voice, force=body.force)
            return job_view(job_id)
        except FileNotFoundError as exc:
            raise HTTPException(404, str(exc)) from exc
        except TTSUnavailableError as exc:
            raise HTTPException(503, str(exc)) from exc

    @app.post("/api/jobs/{job_id}/subtitles")
    def job_subtitles(job_id: str, body: SubtitlesIn) -> dict:
        try:
            services.make_subtitles(ws, job_id, body.method)
            return job_view(job_id)
        except FileNotFoundError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ASRUnavailableError as exc:
            raise HTTPException(503, str(exc)) from exc

    @app.get("/api/asr")
    def asr_info() -> dict:
        asr_id = ws.profile.providers.get(ProviderKind.ASR)
        return {"provider": asr_id, "rights": ws.rights(asr_id) if asr_id else None}

    # ------------------------------------------------------------ images (1.5)

    @app.post("/api/jobs/{job_id}/images")
    def job_images(job_id: str, body: ImagesIn) -> dict:
        try:
            services.make_images(ws, job_id, body.method, body.scenes, body.regenerate, body.force)
            return job_view(job_id)
        except FileNotFoundError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except ImageUnavailableError as exc:
            raise HTTPException(503, str(exc)) from exc
        except (RuntimeError, TimeoutError) as exc:
            raise HTTPException(502, str(exc)) from exc

    @app.get("/api/image")
    def image_info() -> dict:
        image_id = ws.profile.providers.get(ProviderKind.IMAGE)
        status = {"ready": False, "error": None}
        try:
            chosen, _gen, reason = services.image_generator(ws, "auto")
            status = {"ready": chosen == image_id, "error": reason}
        except Exception as exc:  # noqa: BLE001 - status endpoint reports any failure
            status["error"] = str(exc)
        return {
            "provider": image_id,
            "rights": ws.rights(image_id) if image_id else None,
            "placeholder_rights": ws.rights("shortvid-builtin"),
            **status,
        }

    # ------------------------------------------------------------ video (1.6)

    @app.post("/api/jobs/{job_id}/video")
    def job_video(job_id: str, body: VideoIn) -> dict:
        try:
            services.make_video(ws, job_id, body.quality, body.music, body.music_source)
            return job_view(job_id)
        except FileNotFoundError as exc:
            raise HTTPException(404, str(exc)) from exc
        except services.MissingStepError as exc:
            raise HTTPException(409, str(exc)) from exc
        except (ComposerUnavailableError, MusicUnavailableError) as exc:
            raise HTTPException(503, str(exc)) from exc
        except (RuntimeError, ValueError) as exc:
            raise HTTPException(502, str(exc)) from exc

    @app.get("/api/composer")
    def composer_info() -> dict:
        composer_id = ws.profile.providers.get(ProviderKind.COMPOSER)
        status = {"ready": True, "error": None}
        try:
            ws.provider(ProviderKind.COMPOSER).check()
        except Exception as exc:  # noqa: BLE001 - status endpoint reports any failure
            status = {"ready": False, "error": str(exc)}
        return {
            "provider": composer_id,
            "rights": ws.rights(composer_id) if composer_id else None,
            "font_rights": ws.rights("font-be-vietnam-pro"),
            **status,
        }

    # ------------------------------------------------------------ background music (1.7)

    @app.post("/api/jobs/{job_id}/music")
    def job_music(job_id: str, body: MusicIn) -> dict:
        try:
            services.make_music(ws, job_id, body.mood, force=body.force, source=body.source)
            return job_view(job_id)
        except FileNotFoundError as exc:
            raise HTTPException(404, str(exc)) from exc
        except services.MissingStepError as exc:
            raise HTTPException(409, str(exc)) from exc
        except MusicUnavailableError as exc:
            raise HTTPException(503, str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(502, str(exc)) from exc

    @app.get("/api/music")
    def music_info(source: Literal["synth", "library"] | None = None) -> dict:
        music_id = services.music_source_id(ws, source)
        status = {"ready": True, "error": None}
        try:
            ws.provider(ProviderKind.MUSIC, music_id).check()
        except Exception as exc:  # noqa: BLE001 - status endpoint reports any failure
            status = {"ready": False, "error": str(exc)}
        tracks = []
        if music_id == services.MUSIC_LIBRARY:
            for t in services.music_library_tracks(ws):
                label = rights.component_label(music_library.license_entry(t))[0]
                tracks.append({**t.to_dict(), "label": str(label) if t.usable else None})
        return {
            "provider": music_id,
            "source": source or services.music_settings_default_source(ws),
            "rights": ws.rights(music_id),
            "moods": services.music_moods(ws, source),
            "library_dir": str(ws.music_library_dir),
            "tracks": tracks,
            **status,
        }

    # ------------------------------------------------------------ whole pipeline (1.8)
    # One run at a time: the steps already use the whole GPU/CPU. The run happens in a
    # background thread; the UI follows job["run"] through GET /api/jobs/{id}.
    make_lock = threading.Lock()
    app.state.make_job = None
    app.state.make_thread = None

    def run_make(job_id: str, options: services.MakeOptions | None) -> None:
        try:
            services.make_all(ws, options=options, job_id=job_id)
        except Exception:  # noqa: BLE001, S110 - the error is saved in job["run"] by make_all
            pass
        finally:
            app.state.make_job = None
            make_lock.release()

    def start_make(job_id: str, options: services.MakeOptions | None) -> None:
        """Start the background run; the caller holds make_lock (released by run_make)."""
        app.state.make_job = job_id
        thread = threading.Thread(
            target=run_make, args=(job_id, options), name=f"make-{job_id}", daemon=True
        )
        app.state.make_thread = thread
        thread.start()

    def busy() -> HTTPException:
        return HTTPException(409, f"đang làm video khác ({app.state.make_job}) — đợi xong đã")

    @app.post("/api/make")
    def make(body: MakeIn) -> dict:
        if not make_lock.acquire(blocking=False):
            raise busy()
        try:
            job_id = services.create_job(
                ws, body.idea, body.template, body.target_seconds, body.llm, body.source
            )
        except FileNotFoundError as exc:
            make_lock.release()
            raise HTTPException(404, str(exc)) from exc
        except (LookupError, SensitiveTopicError) as exc:
            make_lock.release()
            raise HTTPException(422, str(exc)) from exc
        start_make(
            job_id,
            services.MakeOptions(
                template=body.template,
                target_seconds=body.target_seconds,
                llm=body.llm,
                voice=body.voice,
                images=body.images,
                quality=body.quality,
                music=body.music,
                music_source=body.music_source,
            ),
        )
        return {"job_id": job_id}

    @app.post("/api/jobs/{job_id}/make")
    def resume_make(job_id: str) -> dict:
        """Continue a job from its first unfinished step with the options of its last run."""
        if not make_lock.acquire(blocking=False):
            raise busy()
        try:
            ws.store.get(job_id)
        except FileNotFoundError as exc:
            make_lock.release()
            raise HTTPException(404, str(exc)) from exc
        start_make(job_id, None)
        return {"job_id": job_id}

    @app.get("/api/make")
    def make_status() -> dict:
        return {"running": app.state.make_job}

    ws.data_dir.mkdir(parents=True, exist_ok=True)
    # Generated audio/video. Server listens on 127.0.0.1 only (see `shortvid serve`).
    app.mount("/media", StaticFiles(directory=ws.data_dir), name="media")
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app
