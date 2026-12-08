"""Loading of profiles (which providers to use) and templates (content packs)."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from shortvid.core.providers import ProviderKind


@dataclass(frozen=True)
class Profile:
    name: str
    description: str
    min_vram_gb: float
    providers: dict[ProviderKind, str]
    components: list[str] = field(default_factory=list)
    test_only: bool = False  # e.g. `ci`: fake models, never for videos people publish

    def all_components(self) -> list[str]:
        """Every component id that must pass the license gate."""
        return list(dict.fromkeys([*self.providers.values(), *self.components]))


def find_project_root(start: Path | None = None) -> Path:
    """Walk up from start until the folder containing registry/licenses.toml."""
    here = (start or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        if (folder / "registry" / "licenses.toml").is_file():
            return folder
    raise FileNotFoundError("project root not found (no registry/licenses.toml above cwd)")


def load_profile(path: Path) -> Profile:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return Profile(
        name=data["name"],
        description=data.get("description", ""),
        min_vram_gb=float(data.get("min_vram_gb", 0)),
        providers={ProviderKind(k): v for k, v in data.get("providers", {}).items()},
        components=list(data.get("components", [])),
        test_only=bool(data.get("test_only", False)),
    )


def load_template(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))
