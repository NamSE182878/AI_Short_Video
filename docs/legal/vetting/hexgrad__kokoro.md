# Vetting report: hexgrad/kokoro

- Checked: 2026-12-07T20:38:56 UTC (automated, pre-clone, no code executed)
- Security verdict: **OK**
- Repo license: **Apache-2.0** · commercial: **yes** · permissive
- Stars 10656 · forks 1218 · open issues 233 · owner User
- Created 2025-01-10 · last push 2025-08-06 · archived False · fork False
- Files scanned 30 · skipped 0 · dependencies 34
- License-like files: LICENSE
- HF `hexgrad/Kokoro-82M`: license **apache-2.0** · commercial **yes** (permissive) · gated False · safetensors 0 · pickle 55 · downloads 13733951

## Findings

### LOW (2)
- [stale] no push for over a year
- [pickle-file] `kokoro.js/voices/af_alloy.bin` 54 pickle-format files (prefer safetensors), e.g.

## Review notes (2026-12-08)

- Security: **OK.** No code red flags. Voice files `kokoro.js/voices/*.bin` are flagged only by
  extension; the Python package loads voices from the HF repo.
- License: code Apache-2.0 / weights `hexgrad/Kokoro-82M` Apache-2.0 → commercial **yes**.
- Dependency caution: `misaki[en]` pulls `phonemizer-fork` and `espeakng-loader`
  (espeak-ng is **GPL-3.0**). Using it inside our app bundles GPL code → conditional. Run Kokoro
  as a separate process/service, or use a G2P path without espeak.
- Language: **no Vietnamese voices** in Kokoro → use for English content only. (`misaki[vi]`
  uses `underthesea`, GPL-3.0.)
- Last push 2025-08 (stale > 1 year) — pin a release, expect no upstream fixes.
- Weights are pickle `.pth` → load only from the official HF repo, with `weights_only=True`
  where possible.
- How we may use it: **separate process / optional extra**, English TTS. Pin: latest PyPI
  release of `kokoro` (check before install).
