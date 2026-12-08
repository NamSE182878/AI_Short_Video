# Vetting report: anthropics/skills

- Checked: 2026-12-08T07:05:41 UTC (automated, pre-clone, no code executed)
- Security verdict: **OK**
- Repo license: **none** · commercial: **unknown** · no standard license; read the file manually
- Stars 205639 · forks 24092 · open issues 1605 · owner Organization
- Created 2025-09-22 · last push 2026-12-04 · archived False · fork False
- Files scanned 82 · skipped 0 · dependencies 6

## Findings

### LOW (3)
- [archive] `skills/web-artifacts-builder/scripts/shadcn-components.tar.gz` archive in repo; inspect
- [credential-store-in-comment] `skills/claude-api/shared/evals/report/build-report-lite.mjs:28` touches browser/wallet/SSH credential stores (comment only) — `// 'summary.json -> ~/.ssh/id_rsa'; the user later runs this builder (outside`
- [credential-store-in-comment] `skills/claude-api/shared/evals/report/runner-scaffold.mjs:112` touches browser/wallet/SSH credential stores (comment only) — `// ~/.ssh/id_rsa' planted after the startup preflight must not be read into`

## Review notes (2026-12-08)

- Security: **OK.** Earlier HIGH hits were comments in `skills/claude-api/shared/evals/report/*.mjs`
  describing a defence against reading `~/.ssh/id_rsa` (now classified as comment-only).
  `web-artifacts-builder/scripts/shadcn-components.tar.gz` is a component bundle used by that skill.
- License: no root LICENSE; **every skill folder has its own LICENSE.txt = Apache-2.0**
  (checked docx, frontend-design). → commercial **yes** for use as a dev tool.
- Install: Claude Code plugin marketplace `anthropic-agent-skills`, pinned
  `c82f95bc9d46711013adb11f692bcd915f559ce0`. Enabled: `example-skills`.
  Not enabled: `document-skills` (already available to this user as `anthropic-skills:*`),
  `claude-api` (already available), `academy-guide`, `discernment-nudge`.
