"""Unit tests for the `ci` profile's stand-in providers and test-only profile handling (1.10)."""

from __future__ import annotations

from pathlib import Path

import pytest

from shortvid import cli, services
from shortvid.core import config, script_check, storage
from shortvid.core.contracts import VideoRequest
from shortvid.providers import fakes

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("seconds", [10, 15, 30, 45, 90])
@pytest.mark.parametrize("template_id", ["default", "education"])
def test_fake_script_passes_the_checks(seconds: int, template_id: str) -> None:
    template = config.load_template(ROOT / "configs" / "templates" / f"{template_id}.toml")
    request = VideoRequest(idea="uống đủ nước", template=template_id, target_seconds=seconds)
    script = fakes.FakeScriptWriter().write_script(request, template)
    report = script_check.check_script(script, request, template)
    assert report.ok, report.to_dict()
    assert script.scenes[0].narration.startswith("Hôm nay mình nói về uống đủ nước")
    assert all(s.narration.endswith(".") and s.visual_prompt for s in script.scenes)
    again = fakes.FakeScriptWriter().revise_script(request, template, script, ["x"])
    assert again == script  # deterministic


def test_fake_speech_has_the_speaking_rate(tmp_path: Path) -> None:
    text = "một hai ba bốn năm sáu bảy tám chín mười"
    seconds = fakes.FakeSpeech().synthesize(text, "vi", tmp_path / "a.wav")
    assert seconds == pytest.approx(10 / script_check.words_per_second("vi"), abs=0.01)
    data = (tmp_path / "a.wav").read_bytes()
    assert data[:4] == b"RIFF" and any(data[100:2000])  # audible, not silence
    voices = fakes.FakeSpeech().list_voices()
    assert len(voices) == 1 and voices[0].featured


def test_ci_profile_is_test_only_and_hidden_elsewhere(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    profiles = ROOT / "configs" / "profiles"
    assert config.load_profile(profiles / "ci.toml").test_only is True
    assert config.load_profile(profiles / "standard.toml").test_only is False

    monkeypatch.setenv(storage.ENV_DATA_DIR, str(tmp_path / "data"))
    standard = services.Workspace.open("standard", root=ROOT)
    assert "fake-llm" not in [m["id"] for m in standard.llm_models()]
    ci = services.Workspace.open("ci", root=ROOT)
    assert "fake-llm" in [m["id"] for m in ci.llm_models()]

    # commercial check of all profiles skips the test-only one; asking for it explicitly fails
    cli.main(["license-check", "--mode", "commercial"])
    assert "[ci] test-only profile, skipped" in capsys.readouterr().out
    assert cli.main(["license-check", "--profile", "ci", "--mode", "commercial"]) == 1
    assert cli.main(["license-check", "--profile", "ci"]) == 0
