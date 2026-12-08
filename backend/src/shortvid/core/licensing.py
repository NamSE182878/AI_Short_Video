"""License registry and the commercial-use gate (docs/legal/LICENSE_POLICY.md)."""

from __future__ import annotations

import tomllib
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class Commercial(StrEnum):
    YES = "yes"
    CONDITIONAL = "conditional"
    NO = "no"
    UNKNOWN = "unknown"


class UsageMode(StrEnum):
    DEV = "dev"
    COMMERCIAL = "commercial"


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True)
class LicenseEntry:
    id: str
    kind: str
    name: str
    license: str
    commercial: Commercial
    source: str = ""
    verified: bool = False
    attribution: bool = False
    notes: str = ""
    user_note: str = ""  # plain Vietnamese explanation shown in the UI (SPEC §4)
    test_only: bool = False  # stand-in for tests: videos made with it must never be published
    credit: str = ""  # exact attribution text to show, when the license gives one


@dataclass(frozen=True)
class Finding:
    severity: Severity
    component_id: str
    message: str


REQUIRED_FIELDS = ("kind", "name", "license", "commercial")


def load_registry(path: Path) -> dict[str, LicenseEntry]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    entries: dict[str, LicenseEntry] = {}
    for cid, raw in data.get("components", {}).items():
        missing = [f for f in REQUIRED_FIELDS if f not in raw]
        if missing:
            raise ValueError(f"license entry '{cid}' missing fields: {', '.join(missing)}")
        entries[cid] = LicenseEntry(
            id=cid,
            kind=raw["kind"],
            name=raw["name"],
            license=raw["license"],
            commercial=Commercial(raw["commercial"]),
            source=raw.get("source", ""),
            verified=bool(raw.get("verified", False)),
            attribution=bool(raw.get("attribution", False)),
            notes=raw.get("notes", ""),
            user_note=raw.get("user_note", ""),
            test_only=bool(raw.get("test_only", False)),
        )
    return entries


def check(
    component_ids: Iterable[str],
    entries: dict[str, LicenseEntry],
    mode: UsageMode,
) -> list[Finding]:
    """Check components against the registry. Errors must block a release in commercial mode."""
    findings: list[Finding] = []
    for cid in component_ids:
        entry = entries.get(cid)
        if entry is None:
            findings.append(Finding(Severity.ERROR, cid, "not in license registry"))
            continue
        if mode is UsageMode.DEV:
            if entry.commercial in (Commercial.NO, Commercial.UNKNOWN):
                findings.append(
                    Finding(Severity.WARNING, cid, f"{entry.commercial} for commercial use")
                )
            continue
        if entry.commercial is Commercial.NO:
            findings.append(Finding(Severity.ERROR, cid, f"{entry.license}: non-commercial"))
        elif entry.commercial is Commercial.UNKNOWN:
            findings.append(Finding(Severity.ERROR, cid, "commercial status unknown"))
        elif entry.commercial is Commercial.CONDITIONAL and not entry.verified:
            findings.append(
                Finding(Severity.WARNING, cid, f"{entry.license}: conditional, not verified")
            )
        if entry.attribution:
            findings.append(Finding(Severity.WARNING, cid, "requires attribution"))
    return findings
