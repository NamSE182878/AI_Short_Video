---
name: next-step
description: Do the next unchecked item in docs/ROADMAP.md as one full SDLC iteration — requirements, design, code, tests, review, demo, docs. Use when the user says "làm bước tiếp theo", "next step", "tiếp tục roadmap", or names a roadmap item number (e.g. "làm 1.3").
---

# Next roadmap step = one SDLC iteration (docs/PROCESS.md §2)

1. **Plan.** Read `docs/ROADMAP.md`. Take the item the user named, otherwise the first `[ ]`
   item. Read `CLAUDE.md`, `docs/PROCESS.md` and `docs/ARCHITECTURE.md` if not in context, and
   the relevant `context/` file.
2. **Requirements.** Find the item's acceptance criteria in `SPEC.md` §8. If missing, write them
   first (short, testable bullets). **Restate the step in Vietnamese** in 1–3 lines: goal, files
   to touch, how it will be tested and demoed. If the step needs a download, an install, an
   account, an API key, or a decision that is the user's (e.g. which model), stop and ask.
3. **Design.** If the step changes an architectural decision or adds a technology, write an ADR
   with `/new-adr`. New model, runtime, font or asset → follow `/add-provider` (license entry
   first, `/vet-repo` for external repos/weights). New Python dependency → record its license
   in the registry; reject GPL dependencies that would ship in the packaged app unless the user
   approves.
4. **Code** the smallest version that meets the criteria. Respect layer rules (core = stdlib
   only). Vertical slice (ADR-0005): provider → `services.py` use case → CLI command → API
   endpoint → playground tab, when the step is user-visible.
5. **Test.** Unit tests for new code (no network/GPU). If the step calls a real model, add or
   update an `@pytest.mark.integration` test and run `uv run pytest -m integration`.
   Run `uv run ruff check .`, `uv run pytest`, `uv run shortvid license-check` — all must pass.
   If `uv run` fails because the playground server locks `shortvid.exe`, use `uv run --no-sync`.
6. **Review.** Review your own diff (`/code-review` or `/gstack-review`) and fix real findings.
7. **Demo.** Restart the playground (`.claude/launch.json`, name `playground`) and try the
   feature in the Browser pane the way the owner would. Report what you saw.
8. **Record.** Check every box of the Definition of Done (docs/PROCESS.md §3). Tick the item in
   `docs/ROADMAP.md`, add a line to the roadmap change log, add an entry to `CHANGELOG.md`
   under `Unreleased`, update `MAP.md` if files/folders were added.
9. **Report** in Vietnamese: what was done, how it was verified (tests + demo), which acceptance
   criteria are met, what the next step is. Do not commit unless the user asks.
