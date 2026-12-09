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


EXAMPLE_STATUSES = ("approved", "draft")  # order = preference when choosing examples


def load_template(path: Path) -> dict:
    """A content template plus its example scripts (Q.3) under
    `configs/examples/<template id>/*.toml`, attached as `data["examples"]`, and the
    sensitive-topic list (S.2) `configs/safety/sensitive_topics.toml` as `data["sensitive"]`."""
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    data["examples"] = load_examples(path.parent.parent / "examples" / path.stem)
    data["sensitive"] = load_sensitive_topics(path.parent.parent / "safety" / SENSITIVE_FILE)
    data["grounding"] = load_sensitive_topics(path.parent.parent / "safety" / GROUNDING_FILE)
    return data


SENSITIVE_FILE = "sensitive_topics.toml"
GROUNDING_FILE = "grounding.toml"  # S.3: names always allowed in source-grounded scripts


def load_sensitive_topics(path: Path) -> dict:
    """A parsed safety config file (S.2/S.3); {} when the file is missing (no checks)."""
    return tomllib.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def load_examples(folder: Path) -> list[dict]:
    """Example scripts, one TOML file each: idea, target_seconds, status (approved|draft),
    author, title and `[[scenes]] sentences = [...]`. Missing folder = no examples."""
    examples = []
    for file in sorted(folder.glob("*.toml")) if folder.is_dir() else []:
        data = tomllib.loads(file.read_text(encoding="utf-8"))
        status = data.get("status", "draft")
        if status not in EXAMPLE_STATUSES:
            raise ValueError(f"{file.name}: status must be one of {EXAMPLE_STATUSES}")
        scenes = [list(s.get("sentences", [])) for s in data.get("scenes", [])]
        if not data.get("idea") or not scenes or not all(scenes):
            raise ValueError(f"{file.name}: needs idea and scenes with sentences")
        examples.append(
            {
                "id": file.stem,
                "idea": str(data["idea"]),
                "title": str(data.get("title", "")),
                "target_seconds": int(data.get("target_seconds", 0)),
                "status": status,
                "author": str(data.get("author", "")),
                "scenes": scenes,
            }
        )
    return examples


def pick_examples(examples: list[dict], count: int, target_seconds: int) -> list[dict]:
    """Up to `count` examples for the prompt: approved before drafts, then the closest
    length to the request, then file name (stable)."""
    rank = {s: i for i, s in enumerate(EXAMPLE_STATUSES)}
    ordered = sorted(
        examples,
        key=lambda e: (rank[e["status"]], abs(e["target_seconds"] - target_seconds), e["id"]),
    )
    return ordered[: max(0, count)]
