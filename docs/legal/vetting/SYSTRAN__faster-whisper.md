# Vetting report: SYSTRAN/faster-whisper

- Checked: 2026-12-07T20:36:30 UTC (automated, pre-clone, no code executed)
- Security verdict: **OK**
- Repo license: **MIT** · commercial: **yes** · permissive
- Stars 27318 · forks 2365 · open issues 38 · owner Organization
- Created 2023-02-11 · last push 2026-11-25 · archived False · fork False
- Files scanned 25 · skipped 0 · dependencies 12
- License-like files: LICENSE
- HF `Systran/faster-whisper-small`: license **mit** · commercial **yes** (permissive) · gated False · safetensors 0 · pickle 1 · downloads 8289003
- HF `Systran/faster-whisper-large-v3`: license **mit** · commercial **yes** (permissive) · gated False · safetensors 0 · pickle 1 · downloads 1762059

## Findings

None.

## Review notes (2026-12-08)

- Security: **OK** — no findings. Active (last push 2026-11), 27k stars, organisation owner.
- License: code MIT; weights `Systran/faster-whisper-*` MIT (converted from OpenAI Whisper, MIT)
  → commercial **yes**. Uses CTranslate2 (MIT).
- How we may use it: **import as library** (default ASR). Install from PyPI, pinned.
