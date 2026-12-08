from pathlib import Path

import pytest

from shortvid.core import licensing
from shortvid.core.licensing import Commercial, LicenseEntry
from shortvid.core.rights import Label, UsedComponent, component_label, video_rights

ROOT = Path(__file__).resolve().parents[2]


def entry(cid: str, commercial: str, **kw) -> LicenseEntry:
    return LicenseEntry(
        id=cid,
        kind=kw.pop("kind", "llm"),
        name=cid.upper(),
        license="L",
        commercial=Commercial(commercial),
        **kw,
    )


ENTRIES = {
    "yes": entry("yes", "yes", verified=True),
    "cond": entry("cond", "conditional"),
    "cond-ok": entry("cond-ok", "conditional", verified=True),
    "no": entry("no", "no"),
    "unk": entry("unk", "unknown"),
    "fake": entry("fake", "no", test_only=True),
    "attr": entry("attr", "yes", attribution=True, source="https://x"),
}


@pytest.mark.parametrize(
    ("cid", "label"),
    [
        ("yes", Label.COMMERCIAL),
        ("cond", Label.COMMERCIAL),
        ("no", Label.PERSONAL),
        ("unk", Label.TEST),
        ("fake", Label.TEST),
    ],
)
def test_component_label(cid: str, label: Label) -> None:
    assert component_label(ENTRIES[cid])[0] is label


def test_missing_component_is_test_only() -> None:
    assert component_label(None)[0] is Label.TEST
    out = video_rights([UsedComponent("images", "nope")], ENTRIES)
    assert out["label"] == "test" and out["limiting"] == ["nope"]


def test_lowest_label_wins() -> None:
    used = [UsedComponent("script", "yes"), UsedComponent("voice", "no")]
    out = video_rights(used, ENTRIES)
    assert out["label"] == "personal" and out["emoji"] == "🟡"
    assert out["limiting"] == ["no"]
    assert "Giọng đọc" in out["reasons"][0]
    used.append(UsedComponent("images", "unk"))
    out = video_rights(used, ENTRIES)
    assert out["label"] == "test" and out["limiting"] == ["unk"]


def test_all_commercial() -> None:
    out = video_rights([UsedComponent("script", "yes"), UsedComponent("music", "attr")], ENTRIES)
    assert out["label"] == "commercial" and not out["conditional"]
    assert out["limiting"] == [] and out["reasons"] == []
    assert out["attribution"] == ["ATTR (L) — https://x"]
    assert out["disclaimer"] and out["ai_disclosure"] and out["monetisation_warning"]


def test_conditional_is_commercial_with_conditions() -> None:
    out = video_rights([UsedComponent("voice", "cond"), UsedComponent("font", "cond-ok")], ENTRIES)
    assert out["label"] == "commercial" and out["conditional"]
    assert "có điều kiện" in out["title"]
    assert len(out["reasons"]) == 2
    assert len(out["warnings"]) == 1 and "COND:" in out["warnings"][0]  # only the unverified one


def test_duplicates_are_listed_once() -> None:
    used = [UsedComponent("images", "yes", "cảnh 1"), UsedComponent("images", "yes", "cảnh 2")]
    assert len(video_rights(used, ENTRIES)["components"]) == 1


def test_empty_is_an_error() -> None:
    with pytest.raises(ValueError):
        video_rights([], ENTRIES)


def test_registry_profiles() -> None:
    """The real registry: the ci profile's fakes are 🔴, standard's providers are 🟢."""
    entries = licensing.load_registry(ROOT / "registry" / "licenses.toml")
    ci = [UsedComponent("script", "fake-llm"), UsedComponent("voice", "fake-tts")]
    assert video_rights(ci, entries)["label"] == "test"
    standard = [
        UsedComponent("script", "qwen3-8b"),
        UsedComponent("voice", "vieneu-tts-v3-turbo"),
        UsedComponent("images", "flux1-schnell"),
        UsedComponent("music", "music-synth-builtin"),
        UsedComponent("font", "font-be-vietnam-pro"),
        UsedComponent("composer", "ffmpeg-gpl-build"),
    ]
    out = video_rights(standard, entries)
    assert out["label"] == "commercial" and out["conditional"]


def test_software_conditions_do_not_bind_the_video() -> None:
    """GPL tools (FFmpeg, ComfyUI) run on the user's machine: their conditions are about
    distributing the software, so they neither make the video conditional nor warn."""
    used = [UsedComponent("script", "yes"), UsedComponent("composer", "cond")]
    out = video_rights(used, ENTRIES)
    assert out["label"] == "commercial" and not out["conditional"]
    assert out["reasons"] == [] and out["warnings"] == []
    assert "phân phối" in out["components"][1]["reason"]
    # but an unknown runtime still caps the label
    out = video_rights([UsedComponent("script", "yes"), UsedComponent("runtime", "unk")], ENTRIES)
    assert out["label"] == "test"
