"""Application services: the use cases shared by the CLI and the HTTP API."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from shortvid import providers
from shortvid.core import config, licensing, script_check, storage
from shortvid.core.contracts import Script, VideoRequest
from shortvid.core.providers import ProviderKind, ScriptWriter, SpeechSynthesizer, VoiceInfo
from shortvid.core.registry import registry


@dataclass
class Workspace:
    root: Path
    data_dir: Path
    profile: config.Profile
    models_dir: Path | None = None
    store: storage.JobStore = field(init=False)
    _providers: dict[tuple[ProviderKind, str], Any] = field(init=False, default_factory=dict)

    def __post_init__(self) -> None:
        self.store = storage.JobStore(self.data_dir)

    @classmethod
    def open(cls, profile: str = "standard", root: Path | None = None) -> Workspace:
        root = root or config.find_project_root()
        prof = config.load_profile(root / "configs" / "profiles" / f"{profile}.toml")
        return cls(
            root=root,
            data_dir=storage.resolve_data_dir(root),
            profile=prof,
            models_dir=storage.resolve_models_dir(root),
        )

    def provider(self, kind: ProviderKind, provider_id: str | None = None) -> Any:
        """Create (once per workspace) the provider the profile names for this step."""
        providers.load_all()
        pid = provider_id or self.profile.providers[kind]
        key = (kind, pid)
        if key not in self._providers:
            options: dict[str, Any] = {}
            if kind is ProviderKind.TTS:
                options["models_dir"] = self.models_dir
            self._providers[key] = registry.create(kind, pid, **options)
        return self._providers[key]

    def rights(self, component_id: str) -> dict[str, Any]:
        """Usage-rights info of one component for the UI (full per-video label: roadmap 1.11)."""
        entries = licensing.load_registry(self.root / "registry" / "licenses.toml")
        entry = entries.get(component_id)
        if entry is None:
            return {"component": component_id, "label": "test", "commercial": "unknown"}
        label = {
            licensing.Commercial.YES: "commercial",
            licensing.Commercial.CONDITIONAL: "commercial_conditional",
            licensing.Commercial.NO: "personal",
        }.get(entry.commercial, "test")
        return {
            "component": component_id,
            "name": entry.name,
            "license": entry.license,
            "commercial": str(entry.commercial),
            "label": label,
            "notes": entry.notes,
            "user_note": entry.user_note,
        }

    def templates(self) -> list[dict[str, Any]]:
        out = []
        for path in sorted((self.root / "configs" / "templates").glob("*.toml")):
            data = config.load_template(path)
            out.append({"id": path.stem, "name": data.get("name", path.stem)})
        return out

    def template(self, template_id: str) -> dict:
        path = self.root / "configs" / "templates" / f"{template_id}.toml"
        if not path.is_file():
            raise FileNotFoundError(f"template not found: {template_id}")
        return config.load_template(path)

    def llm_models(self) -> list[dict[str, str]]:
        """LLM providers: id (profile/license id) and the runtime model tag."""
        providers.load_all()
        return [
            {"id": c.info.id, "model": getattr(c, "model", c.info.id)}
            for c in registry.list(ProviderKind.LLM)
        ]


DEFAULT_MAX_ATTEMPTS = 3


@dataclass
class ScriptResult:
    job_id: str
    script: Script
    stats: dict[str, Any]
    check: script_check.CheckReport
    attempts: list[dict[str, Any]]


def _better(new: script_check.CheckReport, old: script_check.CheckReport) -> bool:
    """Fewer blocking issues wins; on a tie, the length closer to the target wins."""
    if new.blocking_count != old.blocking_count:
        return new.blocking_count < old.blocking_count
    return abs(new.estimated_seconds - new.target_seconds) < abs(
        old.estimated_seconds - old.target_seconds
    )


def write_checked_script(
    writer: ScriptWriter,
    request: VideoRequest,
    template: dict,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
) -> tuple[Script, script_check.CheckReport, list[dict[str, Any]]]:
    """Write, check, and ask the model to fix blocking issues; keep the best attempt.

    Bad JSON counts as a failed attempt and triggers a fresh write. Connection errors propagate.
    """
    best: tuple[Script, script_check.CheckReport] | None = None
    attempts: list[dict[str, Any]] = []
    last_format_error: Exception | None = None
    for n in range(1, max_attempts + 1):
        try:
            if best is None or best[1].ok:
                script = writer.write_script(request, template)
            else:
                problems = [i.message for i in best[1].issues if i.blocking]
                script = writer.revise_script(request, template, best[0], problems)
        except script_check.ScriptFormatError as exc:
            last_format_error = exc
            attempts.append({"attempt": n, "format_error": str(exc)})
            continue
        report = script_check.check_script(script, request, template)
        attempts.append(
            {
                "attempt": n,
                "blocking": report.blocking_count,
                "estimated_seconds": report.estimated_seconds,
                "issues": [i.code for i in report.issues],
            }
        )
        if best is None or _better(report, best[1]):
            best = (script, report)
        if best[1].ok:
            break
    if best is None:
        raise script_check.ScriptFormatError(
            f"model failed to return a usable script after {max_attempts} attempts: "
            f"{last_format_error}"
        )
    return best[0], best[1], attempts


def generate_script(
    ws: Workspace,
    idea: str,
    template_id: str = "default",
    target_seconds: int | None = None,
    llm: str | None = None,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
) -> ScriptResult:
    """Idea -> checked script, saved as a job in the data dir."""
    providers.load_all()
    template = ws.template(template_id)
    request = VideoRequest(
        idea=idea,
        template=template_id,
        language=template.get("language", "vi"),
        aspect_ratio=template.get("aspect_ratio", "9:16"),
        target_seconds=target_seconds or int(template.get("target_seconds", 45)),
    )
    llm_id = llm or ws.profile.providers[ProviderKind.LLM]
    writer = registry.create(ProviderKind.LLM, llm_id)
    job_id = ws.store.new_job(request, {"profile": ws.profile.name, "llm": llm_id})
    started = time.perf_counter()
    try:
        script, report, attempts = write_checked_script(writer, request, template, max_attempts)
    except Exception as exc:
        ws.store.update(job_id, status="failed", error=str(exc))
        raise
    stats = {
        "elapsed_s": round(time.perf_counter() - started, 2),
        **getattr(writer, "last_stats", {}),
    }
    ws.store.save_script(job_id, script)
    ws.store.update(
        job_id,
        status="script_ready",
        completed_stages=["script"],
        stats=stats,
        check=report.to_dict(),
        attempts=attempts,
    )
    return ScriptResult(job_id, script, stats, report, attempts)


# ---------------------------------------------------------------- text to speech (roadmap 1.3)


@dataclass
class SpeechResult:
    path: Path
    duration_s: float
    elapsed_s: float
    voice: str | None


def tts_provider(ws: Workspace, tts: str | None = None) -> SpeechSynthesizer:
    return ws.provider(ProviderKind.TTS, tts)


def list_voices(ws: Workspace, tts: str | None = None) -> list[VoiceInfo]:
    return tts_provider(ws, tts).list_voices()


def synthesize_text(
    ws: Workspace, text: str, voice: str | None = None, tts: str | None = None
) -> SpeechResult:
    """Free text -> WAV in <data>/tts/ (playground "try a voice")."""
    from datetime import datetime
    from secrets import token_hex

    out = ws.data_dir / "tts" / f"{datetime.now():%Y%m%d-%H%M%S}-{token_hex(3)}.wav"
    started = time.perf_counter()
    duration = tts_provider(ws, tts).synthesize(text, "vi", out, voice=voice)
    return SpeechResult(out, duration, round(time.perf_counter() - started, 2), voice)


def synthesize_job(
    ws: Workspace,
    job_id: str,
    voice: str | None = None,
    tts: str | None = None,
    force: bool = False,
) -> Script:
    """Audio for every scene of a job's script, saved as audio/scene_XX.wav (resumable).

    A scene is skipped when its audio exists and was made with the same voice and text,
    unless force=True.
    """
    script = ws.store.load_script(job_id)
    if script is None:
        raise FileNotFoundError(f"job {job_id} has no script yet")
    job = ws.store.get(job_id)
    tts_id = tts or ws.profile.providers[ProviderKind.TTS]
    synth = tts_provider(ws, tts_id)
    previous = job.get("tts") or {}
    same_voice = previous.get("voice") == voice and previous.get("provider") == tts_id
    done_texts: dict[str, str] = previous.get("texts", {}) if same_voice else {}
    language = job["request"].get("language", "vi")

    started = time.perf_counter()
    generated = 0
    texts: dict[str, str] = {}
    for scene in script.scenes:
        rel = f"audio/scene_{scene.index:02d}.wav"
        out = ws.store.path_in_job(job_id, rel)
        key = str(scene.index)
        reusable = (
            not force
            and out.is_file()
            and scene.duration_s is not None
            and done_texts.get(key) == scene.narration
        )
        if not reusable:
            scene.duration_s = synth.synthesize(scene.narration, language, out, voice=voice)
            generated += 1
        scene.audio_path = Path(rel)
        texts[key] = scene.narration
        ws.store.save_script(job_id, script)  # persist progress after every scene

    stages = [s for s in job.get("completed_stages", []) if s != "tts"] + ["tts"]
    ws.store.update(
        job_id,
        status="audio_ready",
        completed_stages=stages,
        tts={
            "provider": tts_id,
            "voice": voice,
            "texts": texts,
            "generated": generated,
            "elapsed_s": round(time.perf_counter() - started, 2),
            "total_duration_s": script.total_duration_s,
        },
    )
    return script
