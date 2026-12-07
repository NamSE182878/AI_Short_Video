---
name: next-step
description: Do the next unchecked item in docs/ROADMAP.md end to end — plan, implement, test, tick the checkbox, update CHANGELOG. Use when the user says "làm bước tiếp theo", "next step", "tiếp tục roadmap", or names a roadmap item number (e.g. "làm 1.3").
---

# Next roadmap step

1. Read `docs/ROADMAP.md`. Take the item the user named, otherwise the first `[ ]` item.
   Read `CLAUDE.md` and `docs/ARCHITECTURE.md` if not already in context.
2. **Restate the step in Vietnamese** in 1–3 lines: goal, files to touch, how it will be tested.
   If the step needs a download, an install, an account or an API key, or a decision that is
   the user's (e.g. which model), stop and ask before doing it.
3. If the step brings in any new model, runtime, font or asset: follow `/add-provider`
   (license entry first). Any new Python dependency: record its license in the registry
   notes or the PR description; reject GPL dependencies that would ship in the packaged app
   unless the user approves.
4. Implement the smallest version that satisfies the step. Respect the layer rules
   (core = stdlib only).
5. Add or update tests. Run the test suite and `shortvid license-check`. Both must pass
   (license-check in dev mode must have no ERROR).
6. Tick the item in `docs/ROADMAP.md`, add a line to the roadmap change log, add an entry to
   `CHANGELOG.md` under `Unreleased`.
7. If the step changed an architectural decision, write an ADR with `/new-adr`.
8. Report in Vietnamese: what was done, how it was verified, what the next step is.
   Do not commit unless the user asks.
