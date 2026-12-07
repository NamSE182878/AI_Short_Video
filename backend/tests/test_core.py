"""Core tests. Run from backend/: uv run pytest"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from typing import ClassVar

from shortvid.core import config, hardware, licensing
from shortvid.core.contracts import JobContext, VideoRequest
from shortvid.core.pipeline import Pipeline, StageEvent
from shortvid.core.providers import ProviderInfo, ProviderKind
from shortvid.core.registry import ProviderNotFoundError, ProviderRegistry

ROOT = Path(__file__).resolve().parents[2]


class ContractsTest(unittest.TestCase):
    def test_empty_idea_rejected(self) -> None:
        with self.assertRaises(ValueError):
            VideoRequest(idea="   ")


class RegistryTest(unittest.TestCase):
    def test_register_and_get(self) -> None:
        reg = ProviderRegistry()

        @reg.register
        class FakeLLM:
            info: ClassVar[ProviderInfo] = ProviderInfo(ProviderKind.LLM, "fake", "qwen3-8b")

        self.assertIs(reg.get(ProviderKind.LLM, "fake"), FakeLLM)
        self.assertEqual(reg.list(ProviderKind.TTS), [])
        with self.assertRaises(ProviderNotFoundError):
            reg.get(ProviderKind.TTS, "fake")
        with self.assertRaises(ValueError):
            reg.register(FakeLLM)


class LicensingTest(unittest.TestCase):
    def setUp(self) -> None:
        C = licensing.Commercial
        mk = lambda cid, c, verified=False: licensing.LicenseEntry(  # noqa: E731
            cid, "llm", cid, "X", c, verified=verified
        )
        self.entries = {
            "ok": mk("ok", C.YES),
            "cond": mk("cond", C.CONDITIONAL),
            "cond-v": mk("cond-v", C.CONDITIONAL, verified=True),
            "nc": mk("nc", C.NO),
            "unk": mk("unk", C.UNKNOWN),
        }

    def _errors(self, ids: list[str], mode: licensing.UsageMode) -> set[str]:
        return {
            f.component_id
            for f in licensing.check(ids, self.entries, mode)
            if f.severity is licensing.Severity.ERROR
        }

    def test_commercial_mode_blocks_nc_unknown_and_missing(self) -> None:
        ids = ["ok", "cond", "cond-v", "nc", "unk", "missing"]
        self.assertEqual(
            self._errors(ids, licensing.UsageMode.COMMERCIAL), {"nc", "unk", "missing"}
        )

    def test_dev_mode_only_blocks_missing(self) -> None:
        ids = ["ok", "nc", "unk", "missing"]
        self.assertEqual(self._errors(ids, licensing.UsageMode.DEV), {"missing"})


class HardwareTest(unittest.TestCase):
    def test_tiers(self) -> None:
        def tier(vram: float) -> str:
            gpus = [hardware.GpuInfo("g", vram)] if vram else []
            return hardware.recommend_tier(hardware.HardwareInfo(8, 16, gpus))

        self.assertEqual(tier(0), "lite")
        self.assertEqual(tier(6), "lite")
        self.assertEqual(tier(8188 / 1024), "standard")  # RTX 4070 Laptop
        self.assertEqual(tier(24), "pro")


class PipelineTest(unittest.TestCase):
    def test_runs_in_order_and_resumes(self) -> None:
        calls: list[str] = []

        class S:
            def __init__(self, name: str, fail: bool = False) -> None:
                self.name, self.fail = name, fail

            def run(self, ctx: JobContext) -> None:
                calls.append(self.name)
                if self.fail:
                    raise RuntimeError("boom")

        with tempfile.TemporaryDirectory() as tmp:
            ctx = JobContext("j1", VideoRequest("ý tưởng"), Path(tmp))
            failing = Pipeline([S("a"), S("b", fail=True), S("c")])
            with self.assertRaises(RuntimeError):
                failing.run(ctx)
            self.assertEqual(ctx.completed_stages, ["a"])

            events: list[StageEvent] = []
            Pipeline([S("a"), S("b"), S("c")]).run(ctx, events.append)
            self.assertEqual(calls, ["a", "b", "b", "c"])
            self.assertEqual(events[0].status, "skipped")

    def test_duplicate_stage_names_rejected(self) -> None:
        class S:
            name = "x"

            def run(self, ctx: JobContext) -> None: ...

        with self.assertRaises(ValueError):
            Pipeline([S(), S()])


class ProjectConfigTest(unittest.TestCase):
    """Guards the real repo config: every profile component must be in the license registry."""

    def test_profiles_reference_registered_components(self) -> None:
        entries = licensing.load_registry(ROOT / "registry" / "licenses.toml")
        profiles = sorted((ROOT / "configs" / "profiles").glob("*.toml"))
        self.assertTrue(profiles)
        for path in profiles:
            profile = config.load_profile(path)
            self.assertEqual(profile.name, path.stem)
            for cid in profile.all_components():
                self.assertIn(cid, entries, f"{path.name}: '{cid}' not in licenses.toml")
            for kind, cid in profile.providers.items():
                if kind is not ProviderKind.COMPOSER:
                    self.assertEqual(entries[cid].kind, kind.value, f"{path.name}: {kind}")

    def test_templates_load(self) -> None:
        for path in (ROOT / "configs" / "templates").glob("*.toml"):
            tpl = config.load_template(path)
            self.assertEqual(tpl["id"], path.stem)


if __name__ == "__main__":
    unittest.main()
