"""Pipeline orchestration: runs stages in order over a JobContext, with resume support."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

from shortvid.core.contracts import JobContext

DEFAULT_STAGE_ORDER = ("script", "voice", "visuals", "subtitles", "music", "compose")


class Stage(Protocol):
    name: str

    def run(self, ctx: JobContext) -> None: ...


@dataclass(frozen=True)
class StageEvent:
    stage: str
    status: str  # "started" | "skipped" | "done" | "failed"
    index: int
    total: int
    error: str | None = None


ProgressCallback = Callable[[StageEvent], None]


class Pipeline:
    def __init__(self, stages: Sequence[Stage]) -> None:
        names = [s.name for s in stages]
        if len(names) != len(set(names)):
            raise ValueError(f"duplicate stage names: {names}")
        self.stages = list(stages)

    def run(self, ctx: JobContext, on_event: ProgressCallback | None = None) -> JobContext:
        """Run stages not yet in ctx.completed_stages. Re-raises the first failure."""
        emit = on_event or (lambda _e: None)
        total = len(self.stages)
        for i, stage in enumerate(self.stages, start=1):
            if stage.name in ctx.completed_stages:
                emit(StageEvent(stage.name, "skipped", i, total))
                continue
            emit(StageEvent(stage.name, "started", i, total))
            try:
                stage.run(ctx)
            except Exception as exc:
                emit(StageEvent(stage.name, "failed", i, total, error=str(exc)))
                raise
            ctx.completed_stages.append(stage.name)
            emit(StageEvent(stage.name, "done", i, total))
        return ctx
