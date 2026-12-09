"""Application services: the use cases shared by the CLI and the HTTP API."""

from __future__ import annotations

import json
import subprocess
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from shortvid import providers
from shortvid.core import (
    composition,
    config,
    evaluation,
    grounding,
    licensing,
    music_library,
    rights,
    script_check,
    sensitive,
    storage,
    subtitles,
    visuals,
)
from shortvid.core.contracts import Script, SubtitleCue, VideoRequest, WordTiming
from shortvid.core.providers import (
    ImageUnavailableError,
    ProviderKind,
    ScriptWriter,
    SourceChecker,
    SpeechSynthesizer,
    VoiceInfo,
)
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
            if kind in (ProviderKind.TTS, ProviderKind.ASR):
                options["models_dir"] = self.models_dir
            if kind is ProviderKind.IMAGE and pid != PLACEHOLDER_IMAGE:
                options["workflows_dir"] = self.root / "configs" / "workflows"
            if kind is ProviderKind.MUSIC and pid == MUSIC_LIBRARY:
                options["library_dir"] = self.music_library_dir
            self._providers[key] = registry.create(kind, pid, **options)
        return self._providers[key]

    @property
    def music_library_dir(self) -> Path:
        """The user's licensed music folder (roadmap 1.13)."""
        return storage.resolve_music_library_dir(self.data_dir)

    def licenses(self) -> dict[str, licensing.LicenseEntry]:
        return licensing.load_registry(self.root / "registry" / "licenses.toml")

    def rights(self, component_id: str) -> dict[str, Any]:
        """Usage-rights info of one component for the UI (per-video label: `video_rights`)."""
        entry = self.licenses().get(component_id)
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
        current = self.profile.providers.get(ProviderKind.LLM)
        return [
            {"id": c.info.id, "model": getattr(c, "model", c.info.id)}
            for c in registry.list(ProviderKind.LLM)
            # stand-ins for tests only show up when the profile itself uses them
            if not getattr(c, "test_only", False) or c.info.id == current
        ]


DEFAULT_MAX_ATTEMPTS = 3


@dataclass
class ScriptResult:
    job_id: str
    script: Script
    stats: dict[str, Any]
    check: script_check.CheckReport
    attempts: list[dict[str, Any]]


FACT_ISSUES = ("unsourced_detail", "unsupported_sentence")


def _fact_issues(report: script_check.CheckReport) -> int:
    return sum(1 for i in report.issues if i.blocking and i.code in FACT_ISSUES)


def _better(new: script_check.CheckReport, old: script_check.CheckReport) -> bool:
    """Fewer fact issues wins (a wrong fact is worse than a wrong order or length — a kept
    attempt with a wrong sentence beat a later one that only told events out of order,
    2026-12-09); then fewer blocking issues; then the length closer to the target."""
    if _fact_issues(new) != _fact_issues(old):
        return _fact_issues(new) < _fact_issues(old)
    if new.blocking_count != old.blocking_count:
        return new.blocking_count < old.blocking_count
    return abs(new.estimated_seconds - new.target_seconds) < abs(
        old.estimated_seconds - old.target_seconds
    )


def idea_hits(idea: str, template: dict) -> list[sensitive.Hit]:
    return sensitive.find_sensitive(idea, sensitive.load_policy(template.get("sensitive")))


def check_idea_allowed(idea: str, template: dict, source: str = "") -> None:
    """S.2/S.3: an idea about history, politics or religion needs a source; a given source must
    be usable (200–6000 characters). Raises sensitive.SensitiveTopicError with a plain-Vietnamese
    reason and what to do (also for an unusable source, so callers handle one error)."""
    if source:
        problem = grounding.source_problem(source)
        if problem:
            raise sensitive.SensitiveTopicError(problem, [])
        return
    hits = idea_hits(idea, template)
    if hits:
        raise sensitive.SensitiveTopicError(sensitive.refusal_message(hits), hits)


def judged_sentences(script: Script) -> list[tuple[int, str]]:
    """(scene, sentence) pairs the S.5 judge sees: every sentence, questions included — a hook
    question can take a wrong fact for granted ("Hai Bà Trưng đánh bại quân Đông Hán thế nào?"
    when they lost in the end, found 2026-12-09)."""
    return script_check.script_sentences(script)


def prune_flagged(
    script: Script, verdicts: list[grounding.SentenceVerdict], template: dict
) -> tuple[Script, list[str]] | None:
    """S.5: cut the sentences the judge flagged, when enough is left (`min_kept_share` of the
    judged sentences). Asking the 8B model to rewrite them made scripts worse each round
    (3/3 stopped, 2026-12-09); cutting keeps only sentences already judged faithful.
    Returns (pruned script, cut sentences) or None when pruning is off or would cut too much."""
    cfg = template.get("grounding") or {}
    if not cfg.get("prune_unsupported", True):
        return None
    sentences = judged_sentences(script)
    flagged = grounding.flagged_verdicts(verdicts, len(sentences))
    if not flagged:
        return None
    kept = (len(sentences) - len(flagged)) / max(len(sentences), 1)
    if kept < float(cfg.get("min_kept_share", 0.6)):
        return None
    drop = {sentences[v.index] for v in flagged}
    return script_check.drop_sentences(script, drop), [s for _, s in sorted(drop)]


def check_sentences_against_source(
    writer: Any,
    script: Script,
    request: VideoRequest,
    template: dict,
    report: script_check.CheckReport,
) -> list[grounding.SentenceVerdict] | None:
    """S.5: when a source is given, let the writer's model judge each sentence against it;
    flagged sentences become a blocking `unsupported_sentence` issue in `report`. Runs on every
    attempt, so whichever attempt is kept has been judged (a kept attempt that had skipped the
    judge let a wrong sentence through, 2026-12-09). Returns the verdicts, or None if not run."""
    if not request.source or not isinstance(writer, SourceChecker):
        return None
    if not (template.get("grounding") or {}).get("check_sentences", True):
        return None
    sentences = judged_sentences(script)
    verdicts = writer.check_against_source([s for _, s in sentences], request.source)
    flagged = grounding.flagged_verdicts(verdicts, len(sentences))
    if flagged:
        report.issues.append(
            script_check.Issue(
                "unsupported_sentence", grounding.sentence_fix_message(flagged, sentences)
            )
        )
    return verdicts


def fix_order(script: Script, request: VideoRequest) -> tuple[Script, list[str]] | None:
    """S.7: move sentences told out of the source's order back into place. The 8B model rarely
    reorders when asked (the swap stayed after 3 attempts, 2026-12-09); moving a sentence keeps
    its words, so what the judge passed stays faithful. None if nothing is out of order."""
    if not request.source:
        return None
    found = grounding.misplaced_sentences(script_check.script_sentences(script), request.source)
    if not found:
        return None
    moves = [(m.sentence, m.goes_after, m.goes_before) for m in found]
    moved = script_check.move_sentences(script, moves)
    if moved == script:
        return None
    return moved, [m.sentence[1] for m in found]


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
        verdicts = check_sentences_against_source(writer, script, request, template, report)
        record: dict[str, Any] = {"attempt": n}
        if verdicts is not None:
            record["source_check"] = [asdict(v) for v in verdicts if v.verdict != "supported"]
            pruned = prune_flagged(script, verdicts, template)
            if pruned is not None:
                # every sentence left was judged faithful, so the judge need not run again
                script, record["cut_sentences"] = pruned
                report = script_check.check_script(script, request, template)
        reordered = fix_order(script, request)
        if reordered is not None:
            judged = [i for i in report.issues if i.code == "unsupported_sentence"]
            script, record["moved_sentences"] = reordered
            # same sentences, so the judge's verdicts still hold: keep what it flagged
            report = script_check.check_script(script, request, template)
            report.issues.extend(judged)
        record.update(
            blocking=report.blocking_count,
            estimated_seconds=report.estimated_seconds,
            issues=[i.code for i in report.issues],
        )
        attempts.append(record)
        if best is None or _better(report, best[1]):
            best = (script, report)
        if best[1].ok:
            break
    if best is None:
        raise script_check.ScriptFormatError(
            f"model failed to return a usable script after {max_attempts} attempts: "
            f"{last_format_error}"
        )
    if any(i.code == "sensitive_claim" for i in best[1].issues):
        # S.2: never hand an unverifiable history/politics/religion detail to the next steps
        script = best[0]
        hits = sensitive.find_sensitive(
            f"{script.title}\n" + " ".join(s.narration for s in script.scenes),
            sensitive.load_policy(template.get("sensitive")),
        )
        if request.source:  # name only the terms the source does not back
            hits = sensitive.only_unsourced(hits, request.source)
        raise sensitive.SensitiveTopicError(
            sensitive.drift_message(hits, len(attempts)), hits, attempts
        )
    unsourced = [i for i in best[1].issues if i.code in FACT_ISSUES]
    if unsourced and idea_hits(request.idea, template):
        # S.3: a sensitive topic is only made when every name and number is in the source
        raise sensitive.SensitiveTopicError(
            f"Sau {len(attempts)} lần viết, kịch bản vẫn còn chi tiết hoặc câu không đúng với "
            "nguồn, nên "
            f"dừng lại để tránh sai sự thật. {unsourced[0].message} Hãy đưa nguồn đầy đủ hơn "
            "hoặc thu hẹp ý tưởng.",
            idea_hits(request.idea, template),
            attempts,
        )
    return best[0], best[1], attempts


def create_job(
    ws: Workspace,
    idea: str,
    template_id: str = "default",
    target_seconds: int | None = None,
    llm: str | None = None,
    source: str = "",
) -> str:
    """A new, empty job for an idea (validates the template, the LLM choice and, S.2/S.3, that a
    sensitive idea comes with a usable source)."""
    template = ws.template(template_id)
    source = source.strip()
    check_idea_allowed(idea, template, source)
    llm_id = llm or ws.profile.providers[ProviderKind.LLM]
    providers.load_all()
    registry.get(ProviderKind.LLM, llm_id)  # LookupError for an unknown model
    language = template.get("language", "vi")
    requested = target_seconds or int(template.get("target_seconds", 45))
    seconds = requested
    if source:  # S.6: no longer than the source can fill without adding ideas
        seconds = grounding.fitted_seconds(
            requested,
            source,
            script_check.words_per_second(language),
            template.get("grounding"),
        )
    request = VideoRequest(
        idea=idea,
        template=template_id,
        language=language,
        aspect_ratio=template.get("aspect_ratio", "9:16"),
        target_seconds=seconds,
        source=source,
    )
    extra: dict[str, Any] = {"profile": ws.profile.name, "llm": llm_id}
    if seconds < requested:
        extra["requested_seconds"] = requested
    return ws.store.new_job(request, extra)


def source_length_issue(job: dict[str, Any]) -> script_check.Issue | None:
    """S.6: the warning shown when the length was lowered to fit the source."""
    requested = job.get("requested_seconds")
    fitted = job["request"]["target_seconds"]
    if not requested or requested <= fitted:
        return None
    return script_check.Issue(
        "source_short", grounding.short_source_note(requested, fitted), blocking=False
    )


def generate_script(
    ws: Workspace,
    idea: str,
    template_id: str = "default",
    target_seconds: int | None = None,
    llm: str | None = None,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    job_id: str | None = None,
    source: str = "",
) -> ScriptResult:
    """Idea -> checked script, saved as a job in the data dir. With job_id, fills a job made
    earlier by create_job (the idea/template/length/llm arguments are then taken from it)."""
    providers.load_all()
    if job_id is None:
        job_id = create_job(ws, idea, template_id, target_seconds, llm, source)
    job = ws.store.get(job_id)
    request = VideoRequest(**job["request"])
    template = ws.template(request.template)
    llm_id = job["llm"]
    writer = registry.create(ProviderKind.LLM, llm_id)
    started = time.perf_counter()
    try:
        check_idea_allowed(request.idea, template, request.source)  # e.g. a pre-S.2 job resumed
        script, report, attempts = write_checked_script(writer, request, template, max_attempts)
    except Exception as exc:
        tried = getattr(exc, "attempts", None)  # kept so a stopped script can be looked into
        ws.store.update(
            job_id, status="failed", error=str(exc), **({"attempts": tried} if tried else {})
        )
        raise
    note = source_length_issue(job)
    if note:
        report.issues.insert(0, note)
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
    on_scene: Callable[[int, int], None] | None = None,
) -> Script:
    """Audio for every scene of a job's script, saved as audio/scene_XX.wav (resumable).
    on_scene(done, total) is called before each scene (progress for long runs).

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
    for pos, scene in enumerate(script.scenes):
        if on_scene:
            on_scene(pos, len(script.scenes))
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
    if generated:  # new audio -> later stages (subtitles, video) must be redone
        stages = [s for s in stages if s in ("script", "tts", "images")]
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


# ---------------------------------------------------------------- subtitles (roadmap 1.4)

ESTIMATE_ASR = "align-estimate"


def concat_wavs(paths: list[Path], out: Path) -> float:
    """Join same-format PCM WAV files (one per scene) into one file; returns its duration."""
    import wave

    out.parent.mkdir(parents=True, exist_ok=True)
    params = None
    with wave.open(str(out), "wb") as dst:
        for path in paths:
            with wave.open(str(path), "rb") as src:
                p = src.getparams()
                if params is None:
                    params = p
                    dst.setparams(p)
                elif (p.nchannels, p.sampwidth, p.framerate) != (
                    params.nchannels,
                    params.sampwidth,
                    params.framerate,
                ):
                    raise ValueError(f"audio format differs: {path}")
                dst.writeframes(src.readframes(src.getnframes()))
    return subtitles.wav_duration(out)


def make_subtitles(ws: Workspace, job_id: str, method: str = "auto") -> dict[str, Any]:
    """Word-timed subtitles for a job whose scenes already have audio (step 1.3).

    method: "auto" (profile ASR, falls back to estimate if it is unavailable),
    "whisper" (profile ASR, no fallback) or "estimate" (no model).
    Writes subtitles.json, subtitles.srt and audio/full.wav (all scenes joined).
    """
    script = ws.store.load_script(job_id)
    if script is None or any(s.audio_path is None for s in script.scenes):
        raise FileNotFoundError(f"job {job_id} needs audio for every scene first (step 1.3)")
    job = ws.store.get(job_id)
    template = ws.template(job["request"].get("template", "default"))
    sub_cfg = template.get("subtitles", {})
    words_per_cue = int(sub_cfg.get("words_per_cue", 3))
    max_chars = int(sub_cfg.get("max_chars", subtitles.DEFAULT_MAX_CHARS))
    language = job["request"].get("language", "vi")

    audio_files = [
        ws.store.path_in_job(job_id, scene.audio_path.as_posix()) for scene in script.scenes
    ]

    def run(aligner: Any) -> tuple[list[WordTiming], list[Any], list[dict[str, Any]]]:
        all_words: list[WordTiming] = []
        cues: list[Any] = []
        scenes_out: list[dict[str, Any]] = []
        offset = 0.0
        for scene, audio in zip(script.scenes, audio_files, strict=True):
            duration = subtitles.wav_duration(audio)
            words = subtitles.shift(aligner.align(audio, scene.narration, language), offset)
            all_words.extend(words)
            cues.extend(subtitles.group_cues(words, words_per_cue, max_chars))
            scenes_out.append(
                {
                    "index": scene.index,
                    "start_s": round(offset, 3),
                    "end_s": round(offset + duration, 3),
                }
            )
            offset += duration
        return all_words, cues, scenes_out

    asr_id = ESTIMATE_ASR if method == "estimate" else ws.profile.providers[ProviderKind.ASR]
    fallback_reason = None
    started = time.perf_counter()
    try:
        all_words, cues, scenes_out = run(ws.provider(ProviderKind.ASR, asr_id))
    except Exception as exc:
        if method != "auto" or asr_id == ESTIMATE_ASR:
            raise
        # Whisper missing or broken: redo every scene with the model-free estimate so the
        # whole video uses one method.
        fallback_reason = str(exc)
        asr_id = ESTIMATE_ASR
        all_words, cues, scenes_out = run(ws.provider(ProviderKind.ASR, asr_id))

    full = ws.store.path_in_job(job_id, "audio/full.wav")
    total = concat_wavs(audio_files, full)
    elapsed = round(time.perf_counter() - started, 2)
    data = {
        "method": "estimate" if asr_id == ESTIMATE_ASR else "whisper",
        "provider": asr_id,
        "fallback_reason": fallback_reason,
        "duration_s": round(total, 3),
        "elapsed_s": elapsed,
        "scenes": scenes_out,
        "words": [{"text": w.text, "start_s": w.start_s, "end_s": w.end_s} for w in all_words],
        "cues": [{"start_s": c.start_s, "end_s": c.end_s, "text": c.text} for c in cues],
    }
    folder = ws.store.folder(job_id)
    storage.write_json(folder / "subtitles.json", data)
    # SRT uses CRLF line endings on every OS (most compatible with players/editors).
    (folder / "subtitles.srt").write_text(subtitles.to_srt(cues), encoding="utf-8", newline="\r\n")

    stages = [s for s in job.get("completed_stages", []) if s != "subtitles"] + ["subtitles"]
    ws.store.update(
        job_id,
        status="subtitles_ready",
        completed_stages=stages,
        subtitles={k: data[k] for k in ("method", "provider", "fallback_reason", "elapsed_s")},
    )
    return data


def load_subtitles(ws: Workspace, job_id: str) -> dict[str, Any] | None:
    import json

    path = ws.store.folder(job_id) / "subtitles.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


# ---------------------------------------------------------------- images (roadmap 1.5)

PLACEHOLDER_IMAGE = "image-placeholder"
IMAGES_MANIFEST = "images.json"


def image_generator(ws: Workspace, method: str = "auto") -> tuple[str, Any, str | None]:
    """Pick the image provider: method 'ai' (profile's model via ComfyUI), 'placeholder'
    (no model) or 'auto' (AI if it is ready, else placeholder). Returns (id, provider,
    fallback_reason)."""
    if method not in ("auto", "ai", "placeholder"):
        raise ValueError(f"unknown image method: {method}")
    if method == "placeholder":
        return PLACEHOLDER_IMAGE, ws.provider(ProviderKind.IMAGE, PLACEHOLDER_IMAGE), None
    image_id = ws.profile.providers[ProviderKind.IMAGE]
    try:
        try:
            gen = ws.provider(ProviderKind.IMAGE, image_id)
        except KeyError as exc:
            raise ImageUnavailableError(
                f"cấu hình '{ws.profile.name}' chưa có trình tạo ảnh '{image_id}'"
            ) from exc
        gen.check()
    except ImageUnavailableError as exc:
        if method == "ai":
            raise
        return PLACEHOLDER_IMAGE, ws.provider(ProviderKind.IMAGE, PLACEHOLDER_IMAGE), str(exc)
    return image_id, gen, None


def load_images(ws: Workspace, job_id: str) -> dict[str, Any] | None:
    import json

    path = ws.store.folder(job_id) / IMAGES_MANIFEST
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def make_images(
    ws: Workspace,
    job_id: str,
    method: str = "auto",
    scenes: list[int] | None = None,
    regenerate: bool = False,
    force: bool = False,
) -> dict[str, Any]:
    """One 9:16 image per scene, saved as images/scene_XX.png (resumable).

    A scene is skipped when its image exists for the same prompt and size, unless force.
    A placeholder never replaces an existing AI image. regenerate=True makes a new variant
    (new seed) of the chosen scenes.
    """
    script = ws.store.load_script(job_id)
    if script is None:
        raise FileNotFoundError(f"job {job_id} has no script yet")
    job = ws.store.get(job_id)
    request = job.get("request", {})
    template = ws.template(request.get("template", "default"))
    style = template.get("visuals", {})
    aspect = request.get("aspect_ratio") or template.get("aspect_ratio", "9:16")

    image_id, gen, fallback_reason = image_generator(ws, method)
    width, height = visuals.frame_size(aspect, getattr(gen, "megapixels", 1.0))
    wanted = set(scenes) if scenes else {s.index for s in script.scenes}
    unknown = wanted - {s.index for s in script.scenes}
    if unknown:
        raise ValueError(f"kịch bản không có cảnh {sorted(unknown)}")

    manifest = load_images(ws, job_id) or {"scenes": {}}
    done: dict[str, Any] = manifest.get("scenes", {})
    generated = 0
    for scene in script.scenes:
        if scene.index not in wanted:
            continue
        key = str(scene.index)
        rel = f"images/scene_{scene.index:02d}.png"
        out = ws.store.path_in_job(job_id, rel)
        prompt = visuals.build_prompt(scene.visual_prompt, style.get("style", ""))
        prev = done.get(key)
        reusable = (
            prev is not None
            and not force
            and not regenerate
            and out.is_file()
            and prev.get("prompt") == prompt
            and (
                (  # same model and size
                    prev.get("provider") == image_id
                    and (prev.get("width"), prev.get("height")) == (width, height)
                )
                or (  # never replace an AI image with a placeholder
                    image_id == PLACEHOLDER_IMAGE and prev.get("provider") != PLACEHOLDER_IMAGE
                )
            )
        )
        if not reusable:
            variant = (prev.get("variant", 0) + 1) if (prev and regenerate) else 0
            seed = visuals.scene_seed(job_id, scene.index, variant)
            started = time.perf_counter()
            gen.generate(prompt, out, width, height, negative=style.get("negative", ""), seed=seed)
            done[key] = {
                "index": scene.index,
                "file": rel,
                "prompt": prompt,
                "provider": image_id,
                "seed": seed,
                "variant": variant,
                "width": width,
                "height": height,
                "elapsed_s": round(time.perf_counter() - started, 2),
            }
            generated += 1
        scene.visual_path = Path(rel)
        manifest.update(scenes=done)
        storage.write_json(ws.store.folder(job_id) / IMAGES_MANIFEST, manifest)

    ws.store.save_script(job_id, script)
    complete = all(
        str(s.index) in done and ws.store.path_in_job(job_id, done[str(s.index)]["file"]).is_file()
        for s in script.scenes
    )
    stages = [s for s in job.get("completed_stages", []) if s != "images"]
    if complete:
        stages.append("images")
    manifest.update(
        method="placeholder" if image_id == PLACEHOLDER_IMAGE else "ai",
        provider=image_id,
        fallback_reason=fallback_reason,
        generated=generated,
        complete=complete,
    )
    storage.write_json(ws.store.folder(job_id) / IMAGES_MANIFEST, manifest)
    ws.store.update(
        job_id,
        status="images_ready" if complete else job.get("status"),
        completed_stages=stages,
        images={k: manifest[k] for k in ("method", "provider", "fallback_reason", "complete")},
    )
    return manifest


# ---------------------------------------------------------------- video (roadmap 1.6)

FONTS_DIR = Path("assets") / "fonts" / "be-vietnam-pro" / "ttf"
VIDEO_FILES = {"preview": "video/preview.mp4", "final": "video/final.mp4"}


class MissingStepError(RuntimeError):
    """A previous pipeline step must be done first (message says which tab/command)."""


def _video_inputs(ws: Workspace, job_id: str) -> list[Path]:
    folder = ws.store.folder(job_id)
    # per-scene audio too: new narration makes the video stale even before full.wav is rebuilt
    return [
        *sorted((folder / "audio").glob("scene_*.wav")),
        folder / "audio" / "full.wav",
        folder / "subtitles.json",
        folder / IMAGES_MANIFEST,
        folder / MUSIC_FILE,
    ]


# ---------------------------------------------------------------- background music (1.7)

MUSIC_FILE = "music/background.wav"
NO_MUSIC = "none"
MUSIC_SYNTH = "music-synth-builtin"
MUSIC_LIBRARY = "music-library-local"
MUSIC_SOURCES = {"synth": MUSIC_SYNTH, "library": MUSIC_LIBRARY}


def music_source_id(ws: Workspace, source: str | None) -> str:
    """Provider id for a music source name ("synth", "library", a provider id, None = profile)."""
    if not source:
        return ws.profile.providers[ProviderKind.MUSIC]
    pid = MUSIC_SOURCES.get(source, source)
    if pid not in MUSIC_SOURCES.values():
        raise ValueError(f"nguồn nhạc không hợp lệ: {source} (synth | library)")
    return pid


def music_library_tracks(ws: Workspace) -> list[music_library.Track]:
    return music_library.scan(ws.music_library_dir)


def write_track_sheet(ws: Workspace, audio_name: str) -> Path:
    """Create a license sheet to fill in for a track of the library (never overwrites)."""
    audio = ws.music_library_dir / Path(audio_name).name
    if not audio.is_file():
        raise FileNotFoundError(f"không thấy bài {audio.name} trong {ws.music_library_dir}")
    sheet = music_library.sheet_path(audio)
    if sheet.exists():
        raise FileExistsError(f"đã có phiếu {sheet.name}")
    sheet.write_text(music_library.sheet_template(audio.name), encoding="utf-8")
    return sheet


def music_moods(ws: Workspace, source: str | None = None) -> list[dict[str, str]]:
    provider = ws.provider(ProviderKind.MUSIC, music_source_id(ws, source))
    return [{"id": i, "label": label} for i, label in provider.moods()]


def music_settings_default_source(ws: Workspace) -> str:
    """ "synth" or "library": the profile's music source as a source name."""
    pid = ws.profile.providers[ProviderKind.MUSIC]
    return next((k for k, v in MUSIC_SOURCES.items() if v == pid), "synth")


def music_settings(ws: Workspace, job_id: str) -> dict[str, Any]:
    """The template's [music] table merged with the choice saved on the job."""
    job = ws.store.get(job_id)
    template = ws.template(job["request"].get("template", "default"))
    cfg = {"mood": "calm", "volume_db": composition.MusicMix.volume_db}
    cfg.update(template.get("music", {}))
    saved = job.get("music") or {}
    if saved.get("mood"):
        cfg["mood"] = saved["mood"]
    cfg["source"] = saved.get("source") or music_settings_default_source(ws)
    return cfg


def make_music(
    ws: Workspace,
    job_id: str,
    mood: str | None = None,
    duration_s: float | None = None,
    force: bool = False,
    source: str | None = None,
) -> dict[str, Any]:
    """Write music/background.wav for the job (template mood unless `mood` is given).
    mood="none" turns music off for the job. Reuses the file if mood, source and length still
    fit. source: "synth" | "library" | None = the job's last choice, else the profile's."""
    job = ws.store.get(job_id)
    folder = ws.store.folder(job_id)
    mood = mood or music_settings(ws, job_id)["mood"]
    if mood == NO_MUSIC:
        ws.store.update(job_id, music={"mood": NO_MUSIC})
        return {"mood": NO_MUSIC}
    if duration_s is None:
        subs = load_subtitles(ws, job_id)
        script = ws.store.load_script(job_id)
        if subs and subs.get("scenes"):
            duration_s = max(sc["end_s"] for sc in subs["scenes"])
        elif script and script.total_duration_s:
            duration_s = script.total_duration_s
        else:
            raise MissingStepError("chưa biết độ dài video — làm giọng đọc ở tab ② trước")
    saved = job.get("music") or {}
    provider_id = music_source_id(ws, source or saved.get("source"))
    path = folder / MUSIC_FILE
    track_ok = provider_id != MUSIC_LIBRARY or (
        (saved.get("track") or {}).get("file")
        and (ws.music_library_dir / saved["track"]["file"]).is_file()
    )
    if (
        not force
        and path.is_file()
        and saved.get("mood") == mood
        and saved.get("provider") == provider_id
        and saved.get("duration_s", 0) >= duration_s
        and track_ok
    ):
        return saved
    music = ws.provider(ProviderKind.MUSIC, provider_id)
    started = time.perf_counter()
    track = None
    if provider_id == MUSIC_LIBRARY:
        # same job + mood -> same track; force (= "đổi bài") picks with a new seed
        seed = job_id if not force else f"{job_id}:{time.time_ns()}"
        track = music.choose(mood, seed)
    # a little longer than needed; the composer fades it out at the video's end
    if track is not None:
        music.pick(mood, round(duration_s + 1.0, 2), path, track=track)
    else:
        music.pick(mood, round(duration_s + 1.0, 2), path)
    info = {
        "mood": mood,
        "provider": provider_id,
        "source": next(k for k, v in MUSIC_SOURCES.items() if v == provider_id)
        if provider_id in MUSIC_SOURCES.values()
        else provider_id,
        "file": MUSIC_FILE,
        "duration_s": round(duration_s + 1.0, 2),
        "elapsed_s": round(time.perf_counter() - started, 2),
    }
    if track is not None:
        info["track"] = track.to_dict()
    ws.store.update(job_id, music=info)
    return info


def video_status(ws: Workspace, job_id: str) -> dict[str, Any]:
    """Rendered videos of a job; a video is stale when audio/subtitles/images changed after it."""
    job = ws.store.get(job_id)
    folder = ws.store.folder(job_id)
    newest_input = max(
        (p.stat().st_mtime_ns for p in _video_inputs(ws, job_id) if p.is_file()), default=0
    )
    current_music = (job.get("music") or {}).get("mood")
    out: dict[str, Any] = {}
    for quality, rel in VIDEO_FILES.items():
        path = folder / rel
        info = (job.get("video") or {}).get(quality)
        if info and path.is_file():
            out[quality] = {
                **info,
                "path": rel,
                "mtime_ns": path.stat().st_mtime_ns,
                "stale": path.stat().st_mtime_ns < newest_input
                or ("music" in info and info["music"] != current_music),
                "rights": video_rights(ws, job_id, quality),
            }
    return out


def make_video(
    ws: Workspace,
    job_id: str,
    quality: str = "final",
    mood: str | None = None,
    music_source: str | None = None,
) -> dict[str, Any]:
    """Compose images + narration + karaoke subtitles + background music into
    video/<quality>.mp4. mood=None keeps the job's music choice (template default),
    "none" makes a video without music."""
    rs = composition.settings(quality)
    script = ws.store.load_script(job_id)
    if script is None:
        raise FileNotFoundError(f"job {job_id} has no script yet")
    job = ws.store.get(job_id)
    folder = ws.store.folder(job_id)
    stages = job.get("completed_stages", [])

    audio = folder / "audio" / "full.wav"
    subs = load_subtitles(ws, job_id)
    if "tts" not in stages or not audio.is_file():
        raise MissingStepError("chưa có giọng đọc — làm ở tab ② (hoặc `shortvid tts --job`)")
    if subs is None or "subtitles" not in stages:
        raise MissingStepError(
            "phụ đề chưa có hoặc đã cũ so với giọng đọc — làm ở tab ③ (`shortvid subtitles`)"
        )
    images_data = load_images(ws, job_id) or {}
    images = {
        int(k): folder / v["file"]
        for k, v in (images_data.get("scenes") or {}).items()
        if (folder / v["file"]).is_file()
    }
    if len(images) < len(script.scenes):
        missing = sorted({s.index for s in script.scenes} - set(images))
        raise MissingStepError(f"thiếu ảnh cho cảnh {missing} — làm ở tab ④ (`shortvid images`)")

    shots = composition.plan_shots(subs["scenes"], images)
    cues = [SubtitleCue(c["start_s"], c["end_s"], c["text"]) for c in subs["cues"]]
    words = [WordTiming(w["text"], w["start_s"], w["end_s"]) for w in subs["words"]]
    ass_path = folder / "video" / f"subtitles_{quality}.ass"
    ass_path.parent.mkdir(parents=True, exist_ok=True)
    ass_path.write_text(subtitles.to_ass(cues, words, rs.width, rs.height), encoding="utf-8")

    total = round(shots[-1].end_s - shots[0].start_s, 3)
    music_info = make_music(ws, job_id, mood, duration_s=total, source=music_source)
    mix = None
    if music_info.get("mood") != NO_MUSIC:
        mix = composition.MusicMix(
            folder / MUSIC_FILE, volume_db=float(music_settings(ws, job_id)["volume_db"])
        )

    composer = ws.provider(ProviderKind.COMPOSER)
    out = folder / VIDEO_FILES[quality]
    started = time.perf_counter()
    composer.compose(
        shots, audio, out, rs, subtitles_ass=ass_path, fonts_dir=ws.root / FONTS_DIR, music=mix
    )
    info = {
        "quality": quality,
        "width": rs.width,
        "height": rs.height,
        "fps": rs.fps,
        "duration_s": total,
        "elapsed_s": round(time.perf_counter() - started, 2),
        "music": music_info.get("mood"),
        "music_provider": music_info.get("provider"),
        "music_track": (music_info.get("track") or {}).get("file"),
        "size_bytes": out.stat().st_size,
        "provider": ws.profile.providers[ProviderKind.COMPOSER],
        "scenes": len(shots),
    }
    label = write_video_rights(ws, job_id, quality, info)
    info["rights"] = {k: label[k] for k in ("label", "emoji", "title")} | {
        "file": RIGHTS_FILES[quality]
    }
    videos = dict(job.get("video") or {})
    videos[quality] = info
    new_stages = [s for s in stages if s != "video"]
    if quality == "final":
        new_stages.append("video")
    ws.store.update(
        job_id,
        status="video_ready" if quality == "final" else job.get("status"),
        completed_stages=new_stages,
        video=videos,
    )
    return {**info, "path": VIDEO_FILES[quality]}


# ---------------------------------------------------------------- usage-rights label (1.11)

FONT_COMPONENT = "font-be-vietnam-pro"
RIGHTS_FILES = {
    q: str(Path(rel).with_suffix(".rights.json").as_posix()) for q, rel in VIDEO_FILES.items()
}


def used_components(
    ws: Workspace, job_id: str, quality: str, video: dict[str, Any] | None = None
) -> list[rights.UsedComponent]:
    """Every component that went into the job's rendered video, read from what the job recorded."""
    job = ws.store.get(job_id)
    video = video or (job.get("video") or {}).get(quality) or {}
    used = rights.UsedComponent
    out: list[rights.UsedComponent] = []
    if job.get("llm"):
        out.append(used("script", job["llm"]))
    if (job.get("tts") or {}).get("provider"):
        voice = job["tts"].get("voice") or ""
        out.append(used("voice", job["tts"]["provider"], voice))
    if (job.get("subtitles") or {}).get("provider"):
        out.append(used("subtitles", job["subtitles"]["provider"]))
    scenes: dict[str, list[str]] = {}
    for key, item in sorted(
        ((load_images(ws, job_id) or {}).get("scenes") or {}).items(), key=lambda kv: int(kv[0])
    ):
        scenes.setdefault(item.get("provider") or "unknown", []).append(key)
    for provider_id, keys in scenes.items():
        out.append(used("images", provider_id, "cảnh " + ", ".join(keys)))
    if video.get("music") not in (None, NO_MUSIC) and video.get("music_provider"):
        track = (job.get("music") or {}).get("track")
        if video["music_provider"] == MUSIC_LIBRARY and track:
            out.append(
                used("music", music_library.COMPONENT_PREFIX + track["file"], video["music"])
            )
        else:
            out.append(used("music", video["music_provider"], video["music"]))
    out.append(used("font", FONT_COMPONENT))
    out.append(
        used("composer", video.get("provider") or ws.profile.providers[ProviderKind.COMPOSER])
    )
    for cid in ws.profile.components:
        if cid != FONT_COMPONENT:
            out.append(used("runtime", cid))
    return out


def write_video_rights(
    ws: Workspace, job_id: str, quality: str, video: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Compute the video's usage-rights label (SPEC §4) and save it next to the video."""
    entries = ws.licenses()
    track_data = (ws.store.get(job_id).get("music") or {}).get("track")
    track = None
    if track_data:
        fields = {
            k: v for k, v in track_data.items() if k in music_library.Track.__dataclass_fields__
        }
        fields["moods"], fields["problems"] = tuple(fields.get("moods", ())), ()
        track = music_library.Track(**fields)
        entries[track.component_id] = music_library.license_entry(track)
    data = rights.video_rights(used_components(ws, job_id, quality, video), entries)
    if track and any(c["id"] == track.component_id for c in data["components"]):
        if not (track.source_url and track.checked_on) and track.commercial != "conditional":
            data["warnings"].append(
                f"Nhạc «{track.title or track.file}»: phiếu chưa ghi nguồn hoặc ngày kiểm tra "
                "giấy phép — chưa xác minh"
            )
        if track.content_id:
            data["warnings"].append(
                f"Nhạc «{track.title or track.file}» có đăng ký Content ID: video có thể bị "
                "nhận bản quyền hoặc chia doanh thu"
            )
    data = {
        "job_id": job_id,
        "video": VIDEO_FILES[quality],
        "file": RIGHTS_FILES[quality],
        "profile": ws.profile.name,
        **data,
    }
    data["created_at"] = datetime.now().isoformat(timespec="seconds")
    storage.write_json(ws.store.folder(job_id) / RIGHTS_FILES[quality], data)
    return data


def video_rights(ws: Workspace, job_id: str, quality: str = "final") -> dict[str, Any] | None:
    """The saved label of a rendered video (computed and saved now for videos made before 1.11)."""
    import json

    folder = ws.store.folder(job_id)
    if not (folder / VIDEO_FILES[quality]).is_file():
        return None
    path = folder / RIGHTS_FILES[quality]
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    if not (ws.store.get(job_id).get("video") or {}).get(quality):
        return None
    return write_video_rights(ws, job_id, quality)


# ---------------------------------------------------------------- whole pipeline (1.8)

PIPELINE_STEPS = (
    ("script", "Viết kịch bản"),
    ("tts", "Đọc giọng"),
    ("subtitles", "Làm phụ đề"),
    ("images", "Tạo ảnh"),
    ("video", "Nhạc nền + ghép video"),
)


@dataclass
class MakeOptions:
    template: str = "default"
    target_seconds: int | None = None
    llm: str | None = None
    voice: str | None = None
    images: str = "auto"  # auto | ai | placeholder
    quality: str = "final"
    music: str | None = None  # mood id, "none", or None = template mood
    music_source: str | None = None  # "synth" | "library" | None = job's choice / profile


class _Run:
    """Progress of a whole-pipeline run, saved as job["run"] so the API/UI can follow it."""

    def __init__(
        self,
        ws: Workspace,
        job_id: str,
        options: MakeOptions,
        on_progress: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.ws, self.job_id, self.on_progress = ws, job_id, on_progress
        self.started = time.perf_counter()
        self.state: dict[str, Any] = {
            "state": "running",
            "started_at": datetime.now().isoformat(timespec="milliseconds"),
            "options": asdict(options),
            "steps": [{"id": k, "label": label, "state": "pending"} for k, label in PIPELINE_STEPS],
            "current": None,
            "detail": "",
            "warnings": [],
            "error": None,
            "elapsed_s": 0.0,
        }
        self.save()

    def save(self) -> None:
        self.state["elapsed_s"] = round(time.perf_counter() - self.started, 1)
        self.ws.store.update(self.job_id, run=self.state)
        if self.on_progress:
            self.on_progress(self.state)

    def step(self, key: str) -> dict[str, Any]:
        return next(s for s in self.state["steps"] if s["id"] == key)

    def begin(self, key: str) -> float:
        self.state["current"], self.state["detail"] = key, ""
        self.step(key)["state"] = "running"
        self.save()
        return time.perf_counter()

    def skip(self, key: str) -> None:
        """Step already finished in an earlier run (resume)."""
        item = self.step(key)
        item["state"], item["elapsed_s"] = "skipped", 0.0
        self.save()

    def detail(self, text: str) -> None:
        self.state["detail"] = text
        self.save()

    def done(self, key: str, t0: float) -> None:
        item = self.step(key)
        item["state"], item["elapsed_s"] = "done", round(time.perf_counter() - t0, 1)
        self.state["detail"] = ""
        self.save()

    def warn(self, text: str) -> None:
        self.state["warnings"].append(text)
        self.save()

    def fail(self, exc: BaseException) -> None:
        key = self.state["current"]
        if key:
            self.step(key)["state"] = "failed"
        self.state.update(state="failed", error=f"{type(exc).__name__}: {exc}")
        self.save()
        self.ws.store.update(self.job_id, status="failed", error=str(exc))

    def finish(self) -> None:
        self.state.update(state="done", current=None, detail="")
        self.save()
        job = self.ws.store.get(self.job_id)
        fields: dict[str, Any] = {"error": None}
        if job.get("status") == "failed":  # an earlier run failed; this one fixed it
            done = "video" in job.get("completed_stages", [])
            fields["status"] = "video_ready" if done else "preview_ready"
        self.ws.store.update(self.job_id, **fields)


def pipeline_done(ws: Workspace, job_id: str, quality: str = "final") -> dict[str, bool]:
    """Which pipeline steps of a job are finished and still valid (resume skips these)."""
    job = ws.store.get(job_id)
    stages = set(job.get("completed_stages", []))
    video = video_status(ws, job_id).get(quality)
    return {
        "script": "script" in stages and ws.store.load_script(job_id) is not None,
        "tts": "tts" in stages,
        "subtitles": "subtitles" in stages,
        "images": "images" in stages,
        "video": bool(video and not video["stale"]),
    }


def saved_options(ws: Workspace, job_id: str) -> MakeOptions:
    """Options of the job's last run (or ones matching how the job was created)."""
    job = ws.store.get(job_id)
    saved = (job.get("run") or {}).get("options")
    if saved:
        return MakeOptions(**saved)
    req = job["request"]
    return MakeOptions(
        template=req.get("template", "default"),
        target_seconds=req.get("target_seconds"),
        llm=job.get("llm"),
    )


def make_all(
    ws: Workspace,
    idea: str | None = None,
    options: MakeOptions | None = None,
    job_id: str | None = None,
    on_progress: Callable[[dict[str, Any]], None] | None = None,
    source: str = "",
) -> dict[str, Any]:
    """Idea -> finished video: script, voice, subtitles, images, music + compose, one after the
    other, each saved in the job folder. Progress is in job["run"]; raises on the first error
    (the job keeps everything made so far).

    With job_id the run continues that job (resume, roadmap 1.9): finished steps are skipped,
    unfinished ones redone (voice and images also reuse every scene already made), and the
    options of the last run are reused unless `options` is given."""
    if job_id is None:
        opts = options or MakeOptions()
        if not idea:
            raise ValueError("cần ý tưởng video")
        job_id = create_job(ws, idea, opts.template, opts.target_seconds, opts.llm, source)
    else:
        ws.store.get(job_id)  # FileNotFoundError for an unknown job
        opts = options or saved_options(ws, job_id)
    done = pipeline_done(ws, job_id, opts.quality)
    run = _Run(ws, job_id, opts, on_progress)
    try:
        if done["script"]:
            run.skip("script")
        else:
            t0 = run.begin("script")
            result = generate_script(ws, "", job_id=job_id)
            if not result.check.ok:
                run.warn(
                    f"kịch bản còn {result.check.blocking_count} lỗi sau "
                    f"{len(result.attempts)} lần viết "
                    "— vẫn làm tiếp, xem lại ở tab ①"
                )
            run.done("script", t0)

        if done["tts"]:
            run.skip("tts")
        else:
            t0 = run.begin("tts")
            synthesize_job(
                ws,
                job_id,
                opts.voice,
                on_scene=lambda i, n: run.detail(f"cảnh {i + 1}/{n}"),
            )
            run.done("tts", t0)

        # new audio clears later stages, so re-check what is still valid
        done = pipeline_done(ws, job_id, opts.quality)
        if done["subtitles"]:
            run.skip("subtitles")
        else:
            t0 = run.begin("subtitles")
            subs = make_subtitles(ws, job_id, "auto")
            if subs.get("fallback_reason"):
                run.warn(f"phụ đề dùng thời gian ước lượng: {subs['fallback_reason']}")
            run.done("subtitles", t0)

        if done["images"]:
            run.skip("images")
        else:
            t0 = run.begin("images")
            script = ws.store.load_script(job_id)
            scenes = [s.index for s in script.scenes] if script else []
            placeholder_reason = None
            for pos, index in enumerate(scenes):
                run.detail(f"cảnh {pos + 1}/{len(scenes)}")
                data = make_images(ws, job_id, opts.images, scenes=[index])
                placeholder_reason = placeholder_reason or data.get("fallback_reason")
            if placeholder_reason:
                run.warn(f"dùng ảnh tạm (không phải ảnh AI): {placeholder_reason}")
            run.done("images", t0)

        done = pipeline_done(ws, job_id, opts.quality)
        existing = video_status(ws, job_id).get(opts.quality) or {}
        same_source = opts.music_source is None or music_source_id(
            ws, opts.music_source
        ) == existing.get("music_provider")
        if done["video"] and opts.music in (None, existing.get("music")) and same_source:
            run.skip("video")
            video = {**existing, "path": VIDEO_FILES[opts.quality]}
        else:
            t0 = run.begin("video")
            video = make_video(ws, job_id, opts.quality, opts.music, opts.music_source)
            run.done("video", t0)
    except BaseException as exc:
        run.fail(exc)
        raise
    run.finish()
    return {
        "job_id": job_id,
        "video": video,
        "path": ws.store.folder(job_id) / video["path"],
        "rights": video_rights(ws, job_id, opts.quality),
        "warnings": run.state["warnings"],
        "steps": run.state["steps"],
        "elapsed_s": run.state["elapsed_s"],
    }


# ---------------------------------------------------------------- quality measurement (Q.1)

EVAL_IDEAS = Path("configs") / "eval" / "ideas.toml"


def eval_dir(ws: Workspace) -> Path:
    return ws.data_dir / "eval"


def _git_revision(root: Path) -> str | None:
    """Short commit (+ "-dirty" with uncommitted changes) so a run says what code it measured."""
    try:
        head = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain"],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return head + ("-dirty" if dirty else "")


def _eval_workspace(ws: Workspace, folder: Path) -> Workspace:
    """Same settings and loaded models as ws, but jobs go to the run folder (not the history)."""
    sub = Workspace(
        root=ws.root, data_dir=ws.data_dir, profile=ws.profile, models_dir=ws.models_dir
    )
    sub.store = storage.JobStore(folder)
    sub._providers = ws._providers
    return sub


def _new_eval_folder(ws: Workspace, stage: str) -> Path:
    """<data>/eval/<YYYYmmdd-HHMMSS>-<NN>-<stage>: names sort in the order the runs started."""
    root = eval_dir(ws)
    root.mkdir(parents=True, exist_ok=True)
    stamp = f"{datetime.now():%Y%m%d-%H%M%S}"
    for seq in range(100):
        if any(root.glob(f"{stamp}-{seq:02d}-*")):
            continue
        folder = root / f"{stamp}-{seq:02d}-{stage}"
        try:
            folder.mkdir()
        except FileExistsError:
            continue
        return folder
    raise RuntimeError("too many eval runs in one second")


def _script_item(sub: Workspace, job_id: str) -> dict[str, Any]:
    job = sub.store.get(job_id)
    script = sub.store.load_script(job_id)
    return evaluation.script_metrics(
        job.get("check", {}),
        job.get("attempts", []),
        job.get("stats", {}),
        len(script.scenes) if script else 0,
    )


def run_eval(
    ws: Workspace,
    stage: str = "script",
    label: str = "",
    limit: int | None = None,
    repeat: int = 1,
    ideas_path: Path | None = None,
    options: MakeOptions | None = None,
    on_item: Callable[[int, int, dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Make a script (stage "script") or a whole video (stage "full") for every idea of the fixed
    set and save the automatic metrics in <data>/eval/<run_id>/report.json, next to a hand-scoring
    sheet scores.toml. One failing idea is recorded and the run goes on. Returns the loaded run."""
    if stage not in evaluation.STAGES:
        raise ValueError(f"stage must be one of {evaluation.STAGES}")
    if repeat < 1:
        raise ValueError("repeat must be at least 1")
    ideas = evaluation.load_ideas(ideas_path or ws.root / EVAL_IDEAS)
    if limit:
        ideas = ideas[:limit]
    folder = _new_eval_folder(ws, stage)
    run_id = folder.name
    sub = _eval_workspace(ws, folder)
    (folder / "scores.toml").write_text(evaluation.scores_template(ideas), encoding="utf-8")
    llm_id = (options.llm if options else None) or ws.profile.providers[ProviderKind.LLM]
    model = next((m["model"] for m in ws.llm_models() if m["id"] == llm_id), llm_id)
    report: dict[str, Any] = {
        "schema": evaluation.SCHEMA_VERSION,
        "run_id": run_id,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "label": label,
        "stage": stage,
        "profile": ws.profile.name,
        "llm": f"{llm_id} ({model})" if model != llm_id else llm_id,
        "providers": {str(k): v for k, v in ws.profile.providers.items()},
        "git": _git_revision(ws.root),
        "repeat": repeat,
        "ideas": [asdict(i) for i in ideas],
        "finished": False,
        "results": [],
    }
    total = len(ideas) * repeat
    for idea in ideas:
        for n in range(1, repeat + 1):
            item: dict[str, Any] = {
                "number": idea.number,
                "idea": idea.idea,
                "repeat": n,
                "job_id": None,
                "error": None,
                "script": None,
                "video": None,
            }
            t0 = time.perf_counter()
            try:
                if stage == "script":
                    res = generate_script(
                        sub, idea.idea, idea.template, idea.target_seconds, llm_id
                    )
                    item["job_id"] = res.job_id
                    item["script"] = _script_item(sub, res.job_id)
                else:
                    base = options or MakeOptions()
                    opts = MakeOptions(
                        **{
                            **asdict(base),
                            "template": idea.template,
                            "target_seconds": idea.target_seconds,
                            "llm": llm_id,
                        }
                    )
                    out = make_all(sub, idea.idea, opts)
                    item["job_id"] = out["job_id"]
                    item["script"] = _script_item(sub, out["job_id"])
                    item["video"] = evaluation.video_metrics(
                        out["video"],
                        item["script"]["target_seconds"],
                        out["warnings"],
                        out["steps"],
                        out["rights"],
                    )
            except sensitive.SensitiveTopicError as exc:
                item["blocked"] = str(exc)  # refused on purpose (S.2), not a failure
            except Exception as exc:  # noqa: BLE001 - record it; the rest of the set still runs
                item["error"] = f"{type(exc).__name__}: {exc}"
            item["elapsed_s"] = round(time.perf_counter() - t0, 1)
            report["results"].append(item)
            storage.write_json(folder / "report.json", report)  # partial results survive a stop
            if on_item:
                on_item(len(report["results"]), total, item)
    report["finished"] = True
    storage.write_json(folder / "report.json", report)
    return load_eval_run(ws, run_id)


def load_eval_run(ws: Workspace, run_id: str) -> dict[str, Any]:
    """A saved run with its hand scores, per-idea view and summary."""
    folder = (eval_dir(ws) / run_id).resolve()
    if folder.parent != eval_dir(ws).resolve() or not (folder / "report.json").is_file():
        raise FileNotFoundError(f"eval run not found: {run_id}")
    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    scores_file = folder / "scores.toml"
    scores = (
        evaluation.parse_scores(scores_file.read_text(encoding="utf-8"))
        if scores_file.is_file()
        else {}
    )
    report["scores"] = scores
    report["per_idea"] = evaluation.per_idea(report["results"], scores)
    report["summary"] = evaluation.summarize(report["results"], scores)
    report["folder"] = folder
    return report


def list_eval_runs(ws: Workspace) -> list[dict[str, Any]]:
    """Saved runs, newest first."""
    root = eval_dir(ws)
    if not root.is_dir():
        return []
    runs = []
    for folder in sorted(root.iterdir(), reverse=True):
        if (folder / "report.json").is_file():
            try:
                runs.append(load_eval_run(ws, folder.name))
            except (ValueError, json.JSONDecodeError):
                continue  # a broken scores.toml or report: skip it in the list
    return runs


def previous_eval_run(ws: Workspace, run_id: str) -> str | None:
    """The latest finished run of the same stage made before run_id (the "before" to compare)."""
    stage = load_eval_run(ws, run_id)["stage"]
    for run in list_eval_runs(ws):
        if run["run_id"] < run_id and run["stage"] == stage and run.get("finished"):
            return run["run_id"]
    return None


def compare_eval_runs(ws: Workspace, base_id: str, new_id: str | None = None) -> dict[str, Any]:
    """Compare two runs; new_id defaults to the latest run."""
    if new_id is None:
        runs = list_eval_runs(ws)
        if not runs:
            raise FileNotFoundError("no eval runs yet")
        new_id = runs[0]["run_id"]
    return evaluation.compare(load_eval_run(ws, base_id), load_eval_run(ws, new_id))
