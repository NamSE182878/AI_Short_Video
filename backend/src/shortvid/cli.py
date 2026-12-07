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
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
