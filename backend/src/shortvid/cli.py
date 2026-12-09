"""Command-line entry point. Every feature must be reachable from the CLI first."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from shortvid import __version__
from shortvid.core import config, hardware, licensing


def _cmd_doctor(_args: argparse.Namespace) -> int:
    info = hardware.detect()
    print(f"shortvid {__version__}")
    print(f"CPU threads : {info.cpu_count}")
    print(f"RAM         : {info.ram_gb:.1f} GB")
    if info.gpus:
        for gpu in info.gpus:
            print(f"GPU         : {gpu.name} ({gpu.vram_gb:.1f} GB VRAM, {gpu.vendor})")
    else:
        print("GPU         : no supported GPU detected")
    print(f"Recommended : profile '{hardware.recommend_tier(info)}'")
    return 0


def _cmd_license_check(args: argparse.Namespace) -> int:
    root = config.find_project_root()
    entries = licensing.load_registry(root / "registry" / "licenses.toml")
    profiles_dir = root / "configs" / "profiles"
    names = [args.profile] if args.profile else sorted(p.stem for p in profiles_dir.glob("*.toml"))
    mode = licensing.UsageMode(args.mode)
    errors = 0
    for name in names:
        profile = config.load_profile(profiles_dir / f"{name}.toml")
        if profile.test_only and mode is not licensing.UsageMode.DEV and not args.profile:
            print(f"[{name}] test-only profile, skipped in {mode} mode")
            continue
        findings = licensing.check(profile.all_components(), entries, mode)
        print(f"[{name}] mode={mode} components={len(profile.all_components())}")
        for f in findings:
            print(f"  {f.severity.upper():7} {f.component_id}: {f.message}")
        errors += sum(f.severity is licensing.Severity.ERROR for f in findings)
        if not findings:
            print("  OK")
    return 1 if errors else 0


def _cmd_vet_repo(args: argparse.Namespace) -> int:
    from shortvid.devtools import vet_repo

    report = vet_repo.vet_repo(args.url, hf_models=args.hf, max_files=args.max_files)
    text = vet_repo.to_json(report) if args.json else vet_repo.render_markdown(report)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"report written to {out}")
        lic = report.license
        print(f"security={report.security_verdict} license={lic.spdx} commercial={lic.commercial}")
    else:
        print(text)
    return 1 if report.security_verdict == "BLOCK" else 0


SOURCE_HELP = (
    "UTF-8 text from a reliable source (S.3): the script may only use its names and numbers; "
    "required for history, politics and religion ideas"
)


def _read_source(path: str | None) -> str:
    """S.3: the source text from a UTF-8 file ('' when not given)."""
    return Path(path).read_text(encoding="utf-8-sig") if path else ""


def _cmd_script(args: argparse.Namespace) -> int:
    from shortvid import services
    from shortvid.core.script_check import ScriptFormatError
    from shortvid.core.sensitive import SensitiveTopicError
    from shortvid.providers.llm_ollama import OllamaError

    ws = services.Workspace.open(args.profile)
    try:
        result = services.generate_script(
            ws,
            args.idea,
            args.template,
            args.seconds,
            args.llm,
            source=_read_source(args.source_file),
        )
    except SensitiveTopicError as exc:
        print(f"không viết: {exc}", file=sys.stderr)
        return 2
    except (OllamaError, ScriptFormatError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"# {result.script.title}")
    for scene in result.script.scenes:
        print(f"\n[{scene.index}] {scene.narration}\n    image: {scene.visual_prompt}")
    print(f"\njob {result.job_id} -> {ws.store.folder(result.job_id)}")
    check = result.check
    tries = len(result.attempts)
    print(f"check: ~{check.estimated_seconds:g}s / {check.target_seconds}s, {tries} attempt(s)")
    for issue in check.issues:
        print(f"  {'!' if issue.blocking else '-'} {issue.message}")
    print(f"stats {result.stats}")
    return 0


def _cmd_make(args: argparse.Namespace) -> int:
    from shortvid import services
    from shortvid.core.sensitive import SensitiveTopicError

    ws = services.Workspace.open(args.profile)
    if bool(args.idea) == bool(args.resume):
        print("error: give an idea, or --resume <job_id> (not both)", file=sys.stderr)
        return 2
    options = services.MakeOptions(
        template=args.template,
        target_seconds=args.seconds,
        llm=args.llm,
        voice=args.voice,
        images=args.images,
        quality=args.quality,
        music=args.music,
        music_source=args.music_source,
    )
    if args.resume:
        # keep the last run's options; flags given now override them
        try:
            saved = services.saved_options(ws, args.resume)
        except FileNotFoundError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        defaults = vars(services.MakeOptions())
        given = {k: v for k, v in vars(options).items() if v != defaults[k]}
        options = services.MakeOptions(**{**vars(saved), **given})
    shown: set[str] = set()
    last = {"line": ""}

    def progress(state: dict) -> None:
        for n, step in enumerate(state["steps"], 1):
            key = f"{step['id']}:{step['state']}"
            if step["state"] in ("done", "failed", "skipped") and key not in shown:
                shown.add(key)
                mark = {"done": "ok", "failed": "FAILED", "skipped": "already done"}[step["state"]]
                print(
                    f"[{n}/{len(state['steps'])}] {step['label']}: {mark}"
                    + (f" {step['elapsed_s']}s" if step["state"] == "done" else "")
                )
            elif step["state"] == "running":
                line = f"[{n}/{len(state['steps'])}] {step['label']}… {state['detail']}"
                if line != last["line"]:
                    last["line"] = line
                    print(line, flush=True)
        for warning in state["warnings"]:
            if f"w:{warning}" not in shown:
                shown.add(f"w:{warning}")
                print(f"  ! {warning}")

    try:
        result = services.make_all(
            ws,
            args.idea,
            options,
            job_id=args.resume,
            on_progress=progress,
            source=_read_source(args.source_file),
        )
    except SensitiveTopicError as exc:  # refused on purpose (S.2): nothing to resume
        print(f"không làm video: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 - CLI reports any failure; the job keeps its files
        print(f"error: {exc}", file=sys.stderr)
        job_id = args.resume or next((j["job_id"] for j in ws.store.list(limit=1)), None)
        if job_id:
            print(
                f"job {job_id} keeps the finished steps — fix the problem, then continue with:\n"
                f"  shortvid make --resume {job_id}",
                file=sys.stderr,
            )
        return 1
    video = result["video"]
    print(
        f"done in {result['elapsed_s']}s: {video['width']}x{video['height']} "
        f"{video['duration_s']}s video, music={video['music']}"
    )
    print(f"job {result['job_id']}")
    print(f"-> {result['path']}")
    _print_rights(result["rights"], ws.store.folder(result["job_id"]))
    return 0


def _cmd_eval(args: argparse.Namespace) -> int:
    from shortvid import services
    from shortvid.core import evaluation

    ws = services.Workspace.open(args.profile)
    if args.list:
        runs = services.list_eval_runs(ws)
        if not runs:
            print("chưa có lần đo nào — chạy: shortvid eval")
        for run in runs:
            s = run["summary"]
            state = "" if run.get("finished") else " (chưa xong)"
            print(
                f"{run['run_id']}  {run['stage']:<6} {run['llm']:<22} "
                f"đạt {s['pass_rate']}%  lệch {s['length_error_pct']}%  "
                f"điểm {s['score'] or '—'}  {run['label']}{state}"
            )
        return 0
    if args.compare:
        if len(args.compare) > 2:
            print("error: --compare takes one or two run ids", file=sys.stderr)
            return 2
        try:
            result = services.compare_eval_runs(ws, *args.compare)
        except (FileNotFoundError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        print("\n".join(evaluation.format_compare(result)))
        return 0

    options = services.MakeOptions(
        llm=args.llm, voice=args.voice, images=args.images, quality=args.quality
    )

    def on_item(done: int, total: int, item: dict) -> None:
        head = f"[{done}/{total}] #{item['number']} {item['idea'][:48]}"
        if item.get("blocked"):
            print(f"{head}: từ chối (chủ đề nhạy cảm)", flush=True)
            return
        if item["error"]:
            print(f"{head}: LỖI {item['error']}", flush=True)
            return
        s = item["script"]
        text = (
            f"{head}: {'đạt' if s['ok'] else 'CHƯA ĐẠT'}, ~{s['estimated_seconds']:g}/"
            f"{s['target_seconds']}s (lệch {s['length_error_pct']}%), {s['attempts']} lần viết"
        )
        if item["video"]:
            text += f", video {item['video']['duration_s']:g}s"
        print(f"{text}, {item['elapsed_s']}s", flush=True)

    try:
        run = services.run_eval(
            ws,
            args.stage,
            args.label or "",
            args.limit,
            args.repeat,
            Path(args.ideas) if args.ideas else None,
            options,
            on_item,
        )
    except (FileNotFoundError, ValueError, LookupError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"\nLần đo {run['run_id']} ({run['stage']}, {run['llm']}):")
    print("\n".join(evaluation.format_summary(run["summary"])))
    previous = services.previous_eval_run(ws, run["run_id"])
    if previous:
        print()
        print(
            "\n".join(
                evaluation.format_compare(services.compare_eval_runs(ws, previous, run["run_id"]))
            )
        )
    else:
        print("\n(lần đo đầu tiên ở mức này — lần sau sẽ tự so với lần này)")
    print(f"\nkết quả: {run['folder'] / 'report.json'}")
    print(f"chấm tay: {run['folder'] / 'scores.toml'}  (điền điểm 1–5, rồi --compare để xem)")
    return 1 if run["summary"]["errors"] == run["summary"]["items"] else 0


def _cmd_tts(args: argparse.Namespace) -> int:
    from shortvid import services
    from shortvid.providers.tts_vieneu import TTSUnavailableError

    ws = services.Workspace.open(args.profile)
    try:
        if args.list_voices:
            for v in services.list_voices(ws, args.tts):
                print(f"{'*' if v.featured else ' '} {v.id:16} {v.label}")
            return 0
        if args.job:
            script = services.synthesize_job(ws, args.job, args.voice, args.tts, args.force)
            for scene in script.scenes:
                print(f"[{scene.index}] {scene.duration_s:5.1f}s  {scene.audio_path}")
            print(f"total {script.total_duration_s:.1f}s -> {ws.store.folder(args.job)}")
            return 0
        if not args.text:
            print("error: give TEXT, --job JOB_ID or --list-voices", file=sys.stderr)
            return 2
        result = services.synthesize_text(ws, args.text, args.voice, args.tts)
    except (TTSUnavailableError, FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"{result.path}  {result.duration_s:.1f}s audio in {result.elapsed_s:.1f}s")
    return 0


def _cmd_subtitles(args: argparse.Namespace) -> int:
    from shortvid import services

    ws = services.Workspace.open(args.profile)
    try:
        data = services.make_subtitles(ws, args.job, args.method)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for cue in data["cues"]:
        print(f"{cue['start_s']:7.2f} -> {cue['end_s']:7.2f}  {cue['text']}")
    note = f" (fallback: {data['fallback_reason']})" if data["fallback_reason"] else ""
    print(f"method={data['method']}{note} cues={len(data['cues'])} in {data['elapsed_s']}s")
    print(f"-> {ws.store.folder(args.job) / 'subtitles.srt'}")
    return 0


def _cmd_images(args: argparse.Namespace) -> int:
    from shortvid import services

    ws = services.Workspace.open(args.profile)
    try:
        data = services.make_images(
            ws,
            args.job,
            args.method,
            scenes=args.scene or None,
            regenerate=args.regenerate,
            force=args.force,
        )
    except (FileNotFoundError, ValueError, RuntimeError, TimeoutError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for item in sorted(data["scenes"].values(), key=lambda s: s["index"]):
        print(
            f"scene {item['index']:2d}  {item['provider']:<18} {item['elapsed_s']:6.1f}s  "
            f"{item['file']}"
        )
    note = f" (fallback: {data['fallback_reason']})" if data["fallback_reason"] else ""
    print(f"method={data['method']}{note} generated={data['generated']}")
    print(f"-> {ws.store.folder(args.job) / 'images'}")
    return 0


def _cmd_video(args: argparse.Namespace) -> int:
    from shortvid import services

    ws = services.Workspace.open(args.profile)
    try:
        info = services.make_video(ws, args.job, args.quality, args.music, args.music_source)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(
        f"{info['quality']} {info['width']}x{info['height']} {info['duration_s']}s video "
        f"in {info['elapsed_s']}s ({info['size_bytes'] / 1e6:.1f} MB), music={info['music']}"
    )
    print(f"-> {ws.store.folder(args.job) / info['path']}")
    _print_rights(services.video_rights(ws, args.job, info["quality"]), ws.store.folder(args.job))
    return 0


def _print_rights(data: dict | None, folder: Path) -> None:
    """Usage-rights label of a finished video (SPEC §4, roadmap 1.11)."""
    if not data:
        return
    print(f"\nQuyền sử dụng: {data['emoji']} {data['title']} — {data['allowed']}")
    for reason in data["reasons"]:
        print(f"  - {reason}")
    for warning in data["warnings"]:
        print(f"  ! {warning}")
    for item in data["attribution"]:
        print(f"  ghi công: {item}")
    print(f"  {data['monetisation_warning']}")
    print(f"  {data['ai_disclosure']}")
    print(f"  ({data['disclaimer']})")
    print(f"-> {folder / data['file']}")


def _cmd_music(args: argparse.Namespace) -> int:
    from shortvid import services
    from shortvid.core import music_library
    from shortvid.core.rights import LABEL_INFO, component_label

    ws = services.Workspace.open(args.profile)
    if args.library_template:
        try:
            sheet = services.write_track_sheet(ws, args.library_template)
        except (FileNotFoundError, FileExistsError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        print(f"điền phiếu giấy phép rồi lưu lại: {sheet}")
        return 0
    if args.library:
        tracks = services.music_library_tracks(ws)
        print(f"thư viện nhạc: {ws.music_library_dir}")
        if not tracks:
            print("  (trống) — chép bài nhạc vào đây, mỗi bài kèm phiếu <bài>.license.toml")
        for t in tracks:
            if not t.usable:
                print(f"  ✗ {t.file}: KHÔNG dùng — {'; '.join(t.problems)}")
                continue
            label, _ = component_label(music_library.license_entry(t))
            moods = ", ".join(t.moods) or "mọi tâm trạng"
            print(f"  {LABEL_INFO[label]['emoji']} {t.file}: {t.title} — {t.license} [{moods}]")
            if t.credit:
                print(f"      ghi công: {t.credit}")
        return 0
    if args.list:
        try:
            moods = services.music_moods(ws, args.music_source)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        for mood in moods:
            print(f"{mood['id']:<10} {mood['label']}")
        return 0
    if not args.job:
        print("error: --job is required (or use --list / --library)", file=sys.stderr)
        return 1
    try:
        info = services.make_music(
            ws, args.job, args.mood, force=args.force, source=args.music_source
        )
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if info["mood"] == services.NO_MUSIC:
        print("music off for this job")
        return 0
    print(f"mood={info['mood']} {info['duration_s']}s by {info['provider']}")
    if info.get("track"):
        t = info["track"]
        print(f"track: {t['file']} — {t['title']} ({t['license']})")
    print(f"-> {ws.store.folder(args.job) / info['file']}")
    return 0


def _cmd_comfyui(args: argparse.Namespace) -> int:
    from shortvid.devtools import comfyui

    return comfyui.run(config.find_project_root(), args.port)


def _cmd_serve(args: argparse.Namespace) -> int:
    try:
        import uvicorn

        from shortvid.api.app import create_app
        from shortvid.services import Workspace
    except ImportError:
        print("API extras missing: run `uv sync --extra api`", file=sys.stderr)
        return 1
    print(f"ShortVid playground: http://{args.host}:{args.port}")
    uvicorn.run(create_app(Workspace.open(args.profile)), host=args.host, port=args.port)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="shortvid", description="AI short-video generator")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("doctor", help="detect hardware and recommend a profile").set_defaults(
        func=_cmd_doctor
    )

    lc = sub.add_parser("license-check", help="check profile components against the registry")
    lc.add_argument("--profile", help="profile name (default: all profiles)")
    lc.add_argument("--mode", choices=[m.value for m in licensing.UsageMode], default="dev")
    lc.set_defaults(func=_cmd_license_check)

    vr = sub.add_parser("vet-repo", help="vet a GitHub repo (and HF models) before cloning")
    vr.add_argument("url", help="GitHub repository URL")
    vr.add_argument("--hf", action="append", default=[], help="Hugging Face model id to check")
    vr.add_argument("--max-files", type=int, default=400, help="max source files to scan")
    vr.add_argument("--out", help="write the report to this file")
    vr.add_argument("--json", action="store_true", help="JSON instead of Markdown")
    vr.set_defaults(func=_cmd_vet_repo)

    sc = sub.add_parser("script", help="write a video script from an idea (LLM)")
    sc.add_argument("idea", help="the video idea")
    sc.add_argument("--template", default="default")
    sc.add_argument("--seconds", type=int, help="target length (default: from template)")
    sc.add_argument("--llm", help="LLM provider id (default: from profile)")
    sc.add_argument("--source-file", metavar="TXT", help=SOURCE_HELP)
    sc.add_argument("--profile", default="standard")
    sc.set_defaults(func=_cmd_script)

    mk = sub.add_parser(
        "make", help="idea -> finished video (script, voice, subtitles, images, music)"
    )
    mk.add_argument("idea", nargs="?", help="the video idea")
    mk.add_argument(
        "--resume", metavar="JOB", help="continue this job from its first unfinished step"
    )
    mk.add_argument("--template", default="default")
    mk.add_argument("--seconds", type=int, help="target length (default: from template)")
    mk.add_argument("--llm", help="LLM provider id (default: from profile)")
    mk.add_argument("--source-file", metavar="TXT", help=SOURCE_HELP)
    mk.add_argument("--voice", help="voice id (see `shortvid tts --list-voices`)")
    mk.add_argument("--images", choices=["auto", "ai", "placeholder"], default="auto")
    mk.add_argument("--quality", choices=["preview", "final"], default="final")
    mk.add_argument("--music", metavar="MOOD", help="music mood or 'none' (default: template)")
    mk.add_argument(
        "--music-source",
        choices=["synth", "library"],
        help="music made by the app (synth) or from your licensed library (default: profile)",
    )
    mk.add_argument("--profile", default="standard")
    mk.set_defaults(func=_cmd_make)

    ev = sub.add_parser(
        "eval", help="measure quality on the fixed idea set (configs/eval) and compare runs"
    )
    ev.add_argument(
        "--stage",
        choices=["script", "full"],
        default="script",
        help="script only (fast) or the whole video",
    )
    ev.add_argument("--label", help="what changed since the last run (saved with the run)")
    ev.add_argument("--limit", type=int, help="only the first N ideas")
    ev.add_argument("--repeat", type=int, default=1, help="run each idea N times")
    ev.add_argument("--ideas", help="idea file (default: configs/eval/ideas.toml)")
    ev.add_argument("--llm", help="LLM provider id (default: from profile)")
    ev.add_argument("--voice", help="voice id (stage full)")
    ev.add_argument("--images", choices=["auto", "ai", "placeholder"], default="auto")
    ev.add_argument("--quality", choices=["preview", "final"], default="final")
    ev.add_argument("--list", action="store_true", help="list saved runs")
    ev.add_argument(
        "--compare", nargs="+", metavar="RUN", help="compare run A with run B (default: latest)"
    )
    ev.add_argument("--profile", default="standard")
    ev.set_defaults(func=_cmd_eval)

    tt = sub.add_parser("tts", help="text to speech (free text or a job's script)")
    tt.add_argument("text", nargs="?", help="text to read")
    tt.add_argument("--job", help="read every scene of this job's script")
    tt.add_argument("--voice", help="voice id (see --list-voices)")
    tt.add_argument("--list-voices", action="store_true")
    tt.add_argument(
        "--force", action="store_true", help="regenerate scenes that already have audio"
    )
    tt.add_argument("--tts", help="TTS provider id (default: from profile)")
    tt.add_argument("--profile", default="standard")
    tt.set_defaults(func=_cmd_tts)

    st = sub.add_parser("subtitles", help="word-timed subtitles for a job with audio")
    st.add_argument("--job", required=True, help="job id (needs audio, see `shortvid tts`)")
    st.add_argument("--method", choices=["auto", "whisper", "estimate"], default="auto")
    st.add_argument("--profile", default="standard")
    st.set_defaults(func=_cmd_subtitles)

    im = sub.add_parser("images", help="one 9:16 image per scene of a job (ComfyUI)")
    im.add_argument("--job", required=True, help="job id (needs a script)")
    im.add_argument("--method", choices=["auto", "ai", "placeholder"], default="auto")
    im.add_argument("--scene", type=int, action="append", help="only this scene (repeatable)")
    im.add_argument("--regenerate", action="store_true", help="new variant (new seed)")
    im.add_argument("--force", action="store_true", help="redo images that already exist")
    im.add_argument("--profile", default="standard")
    im.set_defaults(func=_cmd_images)

    vd = sub.add_parser("video", help="compose images + voice + karaoke subtitles into an MP4")
    vd.add_argument("--job", required=True, help="job id (needs images, audio and subtitles)")
    vd.add_argument("--quality", choices=["preview", "final"], default="final")
    vd.add_argument(
        "--music", metavar="MOOD", help="music mood (see `shortvid music --list`) or 'none'"
    )
    vd.add_argument(
        "--music-source",
        choices=["synth", "library"],
        help="music made by the app (synth) or from your licensed library (default: profile)",
    )
    vd.add_argument("--profile", default="standard")
    vd.set_defaults(func=_cmd_video)

    mu = sub.add_parser(
        "music", help="background music for a job (made by the app, or your licensed library)"
    )
    mu.add_argument("--job", help="job id (needs voice audio for the length)")
    mu.add_argument("--mood", help="calm, uplifting, energetic, emotional or 'none' (off)")
    mu.add_argument("--force", action="store_true", help="make it again")
    mu.add_argument("--list", action="store_true", help="list the moods")
    mu.add_argument(
        "--library", action="store_true", help="list your music library and each track's license"
    )
    mu.add_argument(
        "--library-template", metavar="TRACK", help="write a license sheet to fill in for TRACK"
    )
    mu.add_argument(
        "--music-source",
        choices=["synth", "library"],
        help="music made by the app (synth) or from your licensed library (default: profile)",
    )
    mu.add_argument("--profile", default="standard")
    mu.set_defaults(func=_cmd_music)

    cu = sub.add_parser("comfyui", help="start the local ComfyUI server (tools/ComfyUI)")
    cu.add_argument("--port", type=int, default=8188)
    cu.set_defaults(func=_cmd_comfyui)

    sv = sub.add_parser("serve", help="run the HTTP API + playground UI")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--port", type=int, default=8000)
    sv.add_argument("--profile", default="standard")
    sv.set_defaults(func=_cmd_serve)
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Vietnamese messages on a Windows console
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
