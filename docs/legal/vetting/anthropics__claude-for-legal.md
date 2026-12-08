# Vetting report: anthropics/claude-for-legal

- Checked: 2026-12-08T07:05:56 UTC (automated, pre-clone, no code executed)
- Security verdict: **OK**
- Repo license: **Apache-2.0** · commercial: **yes** · permissive
- Stars 10199 · forks 2003 · open issues 106 · owner Organization
- Created 2026-04-21 · last push 2026-12-05 · archived False · fork False
- Files scanned 5 · skipped 0 · dependencies 0
- License-like files: LICENSE

## Findings

None.

## Review notes (2026-12-08)

- Security: **OK** — no findings. Official Anthropic repo. Plugin hooks files are empty (`{"hooks": {}}`).
- License: Apache-2.0 → commercial **yes** (dev tool). Outputs are drafts, **not legal advice**;
  a lawyer must review (Roadmap 6.1).
- Install: marketplace `claude-for-legal`, pinned `4a6c651889c97cc9140580363c73e0eb17379c2b`.
  Enabled (relevant to this product): `ip-legal` (licences, open-source compliance, DMCA),
  `privacy-legal` (personal/voice data, PIA), `ai-governance-legal` (AI use-case triage, impact
  assessment), `product-legal` (launch review), `commercial-legal` (vendor/ToS/contracts, e.g.
  voice-actor agreements). Other practice areas left off to save context.
- Skills are written mainly for US/EU law; Vietnamese law points must be added by us/our lawyer.
