# AGENTS.md

Rules for any AI coding agent (Codex, Cursor, Gemini, Copilot…) working in this repo.
Claude Code reads `CLAUDE.md`; **the same rules apply to every agent** — read these first:

1. [CLAUDE.md](CLAUDE.md) — non-negotiable rules, commands, conventions.
2. [MAP.md](MAP.md) — where things live and where to save new files.
3. [SPEC.md](SPEC.md) — what the product must do.
4. [docs/ROADMAP.md](docs/ROADMAP.md) — what to do next.
   [docs/PROCESS.md](docs/PROCESS.md) — SDLC: iteration steps and the Definition of Done.
5. [WORKTREE.md](WORKTREE.md) — rules when several agents work in parallel.

Short version: license gate first, core stays stdlib-only, config over code, CLI first,
small steps with tests, never clone/install third-party code before `/vet-repo`,
no commits/pushes unless asked, reply to the user in Vietnamese.
