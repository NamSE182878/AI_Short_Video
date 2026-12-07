# Vetting report: comfyanonymous/ComfyUI

- Checked: 2026-12-07T20:37:03 UTC (automated, pre-clone, no code executed)
- Security verdict: **OK**
- Repo license: **GPL-3.0** · commercial: **conditional** · GPL: run as a separate process; distributing it needs a source offer
- Stars 150373 · forks 18012 · open issues 5783 · owner Organization
- Created 2023-01-17 · last push 2026-12-07 · archived False · fork False
- Files scanned 400 · skipped 690 · dependencies 39
- License-like files: LICENSE

## Findings

None.

## Review notes (2026-12-08)

- Security: **OK** for the core repo. ⚠️ The main risk with ComfyUI is **custom nodes** —
  third-party code, several past malware incidents in the ecosystem. Every custom node is a
  separate repo and must be vetted with `/vet-repo` before install. Do not use ComfyUI-Manager
  to auto-install unvetted nodes.
- License: **GPL-3.0** → commercial **conditional**. Running ComfyUI as a separate server that
  our app calls over its HTTP API is generally treated as separate programs; importing its
  Python code into our app, or shipping it inside our installer, triggers GPL obligations
  (offer full source of the GPL parts). Recommended: users install ComfyUI themselves, or we
  ship it unmodified with its source + licence — decide in an ADR before Phase 5 packaging.
- Models loaded in ComfyUI (SDXL, FLUX, Wan, …) each have their own licence — vet separately.
- Do not expose the ComfyUI server beyond localhost (it has no authentication by default).
- How we may use it: **separate process via HTTP API**. Pin a release tag.
