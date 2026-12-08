# Vetting report: garrytan/gstack

- Checked: 2026-12-08T07:05:46 UTC (automated, pre-clone, no code executed)
- Security verdict: **BLOCK**
- Repo license: **MIT** · commercial: **yes** · permissive
- Stars 142857 · forks 21264 · open issues 42 · owner User
- Created 2026-03-11 · last push 2026-12-08 · archived False · fork False
- Files scanned 400 · skipped 2930 · dependencies 21
- License-like files: LICENSE, NOTICE.md

## Findings

### HIGH (1)
- [download-exec] `lib/agent-prose-invariants.ts:81` download piped straight into an interpreter — `/^(?:git|bun|npm|pnpm|yarn|npx|bunx|gh|rm|mv|cp|chmod|chown|sudo|pkill|kill|killall|curl|wget|ssh|scp|rsync|docker|kubectl|helm|terraform|fly|wrangler|vercel|he`

### LOW (1)
- [download-exec-in-comment] `careful/bin/check-careful.sh:1553` download piped straight into an interpreter (comment only) — `# format or wipe of a whole disk. curl|sh stays allowed: hard-denying it would`

## Review notes (2026-12-08)

- Security: **OK after review.** Remaining HIGH: `lib/agent-prose-invariants.ts:81` is a regex
  listing command names (`curl`, `wget`, …) for a prose linter — not executed as a command.
- License: MIT (+ NOTICE.md) → commercial **yes** (dev tool).
- ⚠️ Install footprint: the plugin in the marketplace is only an *installer* (SessionStart hook
  prints setup status). Real gstack needs **Bun ≥ 1.3.3** and `./setup`, which clones into
  `~/.claude/skills/gstack`, compiles local tools, and **adds hooks to the user-level
  `~/.claude/settings.json`** (destructive-command guard, skill contracts, timeline cleanup).
  Some skill names overlap Claude Code built-ins (`/review`, `/ship`).
- Install: marketplace `gstack` registered, pinned `494c06df7d04df4990b29abcc4bc3795fdc6aa9c`;
  plugin **disabled** until the user approves installing Bun and running setup.

## Install record (2026-12-08, approved by owner)

- Bun 1.4.5 installed via npm package `bun` (maintainers: Oven; repo oven-sh/bun) — winget
  portable install failed with a local database error.
- Backup of user settings: `~/.claude/settings.json.bak-before-gstack-20261208`.
- gstack fetched at pinned commit `494c06df7d04df4990b29abcc4bc3795fdc6aa9c` into
  `~/.claude/skills/gstack` (user level — available in every project on this machine).
- `./setup --host claude --prefix --no-browser --no-plan-tune-hooks` → gstack 1.109.1.0,
  Core-10 skills linked as `/gstack-*` (prefix avoids clashing with built-in `/review`, `/ship`).
- Hooks added to `~/.claude/settings.json`: PreToolUse destructive-command guard, Stop
  skill-contracts, Stop session-timeline cleanup. Turn off: `gstack-config set <name> off`.
- Chromium not installed (browser skills such as `/gstack-qa` on a web UI need it later:
  re-run `./setup` without `--no-browser` — vet first if the commit changed).
- Project plugin `gstack@gstack` enabled (SessionStart status check only).
- **Upgrades (`/gstack-upgrade`) move off the vetted commit → run `/vet-repo` first.**
- Uninstall: `docs/uninstall.md` in the gstack checkout; restore the settings backup.
