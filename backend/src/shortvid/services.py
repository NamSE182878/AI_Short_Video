"""Application services: the use cases shared by the CLI and the HTTP API."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from shortvid import providers
from shortvid.core import config, script_check, storage
from shortvid.core.contracts import Script, VideoRequest
from shortvid.core.providers import ProviderKind, ScriptWriter
from shortvid.core.registry import registry


@dataclass
class Workspace:
    root: Path
    data_dir: Path
    profile: config.Profile
    store: storage.JobStore = field(init=False)

    def __post_init__(self) -> None:
        self.store = storage.JobStore(self.data_dir)

    @classmethod
    def open(cls, profile: str = "standard", root: Path | None = None) -> Workspace:
        root = root or config.find_project_root()
        prof = config.load_profile(root / "configs" / "profiles" / f"{profile}.toml")
        return cls(root=root, data_dir=storage.resolve_data_dir(root), profile=prof)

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
        if best is None or report.blocking_count < best[1].blocking_count:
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
