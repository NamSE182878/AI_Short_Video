---
name: release
description: Prepare a versioned release (SemVer) following docs/PROCESS.md §6 — Definition of Done check, full tests, license audit, CHANGELOG section, version bump, git tag. Use when the user says "phát hành", "release", "ra bản", "đóng phiên bản", or a roadmap Phase is finished.
---

# Release

Never push, publish a GitHub Release or upload anything without the user's explicit yes.

1. **Decide the version.** Read `CHANGELOG.md` (Unreleased) and `docs/ROADMAP.md`. Phase finished
   → bump MINOR (`0.1.0`, `0.2.0`…); only fixes → bump PATCH. Propose the number and the list of
   roadmap items included; wait for the user's confirmation.
2. **Gate — all must pass** (stop and report if one fails):
   - Every included roadmap item is `[x]` and meets its SPEC §8 acceptance criteria.
   - From `backend/`: `uv sync --locked --extra dev --extra api`, `uv run ruff check .`,
     `uv run ruff format --check .`, `uv run pytest`, `uv run pytest -m integration`
     (and `-m e2e` once it exists).
   - `uv run shortvid license-check --mode dev` has no ERROR.
   - `uv run shortvid license-check --mode commercial`: list every blocker. A release may go
     out with blockers only as a **non-commercial / test** build — say so in the notes.
   - Delegate a review to the `license-auditor` agent for new components since the last tag.
   - `git status` clean apart from release files; no secrets, models or `data/` tracked.
3. **Write the release.**
   - Move `## [Unreleased]` entries into `## [X.Y.Z] - YYYY-MM-DD` in `CHANGELOG.md`; leave an
     empty `## [Unreleased]` on top.
   - Set the version in `backend/pyproject.toml` and `backend/src/shortvid/__init__.py`;
     run `uv lock`.
   - Add a line to the roadmap change log: "vX.Y.Z released".
   - Draft release notes in Vietnamese for non-technical users: what is new, how to try it,
     known limits, the usage-rights label status (🟢/🟡/🔴) of the default profile.
4. **Commit and tag** only when the user asked: commit `Release vX.Y.Z`, then
   `git tag -a vX.Y.Z -m "vX.Y.Z"`. Ask before `git push --follow-tags` and before creating a
   GitHub Release (`gh release create`).
5. **Report** in Vietnamese: version, gate results, blockers, what was (not) pushed.
