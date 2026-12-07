---
name: license-audit
description: Audit licensing — re-verify entries in registry/licenses.toml, check Python/JS dependency licenses, and report commercial-release blockers. Use before a release, when the user asks "kiểm tra giấy phép / pháp lý", or periodically.
---

# License audit

1. Run `shortvid license-check --mode commercial` (from `backend/src`). List every ERROR and
   WARNING.
2. For each registry entry with `verified = false` (or verified more than 6 months ago):
   open its `source`, read the current license / terms, and update `license`, `commercial`,
   `attribution`, `notes` (with today's date). Mark `verified = true` only after reading it.
   If you cannot reach the source, leave it unverified and say so.
3. Dependencies:
   - Python: list installed packages and their licenses (e.g. `pip-licenses` if available —
     ask before installing it). Flag GPL/AGPL/SSPL/non-commercial ones that would ship.
   - Frontend (once it exists): `npx license-checker --summary` (ask first).
4. Output check (when providers exist): fonts embedded in videos, music tracks, stock assets —
   each must trace to a registry entry or a per-asset license record.
5. Report in Vietnamese as a table: component · license · commercial · status · action needed.
   End with the blockers for a commercial release. Remind that this is risk screening, not
   legal advice; final review by a lawyer (Roadmap 6.1).
6. Do not change profiles to swap components without the user's agreement.
