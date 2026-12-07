"""Command-line entry point. Every feature must be reachable from the CLI first."""

from __future__ import annotations

import argparse
import sys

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
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
