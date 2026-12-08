# Vetting report: ollama/ollama

- Checked: 2026-12-08T07:18:42 UTC (automated, pre-clone, no code executed)
- Security verdict: **REVIEW**
- Repo license: **MIT** · commercial: **yes** · permissive
- Stars 189551 · forks 19466 · open issues 5004 · owner Organization
- Created 2023-06-26 · last push 2026-12-08 · archived False · fork False
- Files scanned 65 · skipped 0 · dependencies 58
- License-like files: LICENSE
- HF `Qwen/Qwen3-8B`: license **apache-2.0** · commercial **yes** (permissive) · gated False · safetensors 5 · pickle 0 · downloads 5396839
- HF `Qwen/Qwen3-4B`: license **apache-2.0** · commercial **yes** (permissive) · gated False · safetensors 3 · pickle 0 · downloads 3189011

## Findings

### MEDIUM (3)
- [osv-malicious] npm:@tanstack/react-router: package had malicious releases — `MAL-2026-3465`
- [osv-malicious] npm:@tanstack/react-router-devtools: package had malicious releases — `MAL-2026-3466`
- [osv-malicious] npm:@tanstack/router-plugin: package had malicious releases — `MAL-2026-3477`

### LOW (3)
- [official-installer] `scripts/install.ps1:10` official installer piped to a shell — `irm https://ollama.com/install.ps1 | iex`
- [official-installer] `scripts/install.ps1:14` official installer piped to a shell — `$env:OLLAMA_VERSION="0.5.7"; irm https://ollama.com/install.ps1 | iex`
- [official-installer] `scripts/install.ps1:18` official installer piped to a shell — `$env:OLLAMA_CHANNEL="preview"; irm "https://ollama.com/install.ps1?channel=preview" | iex`

## Review notes (2026-12-08)

- Security: **OK after review.** MEDIUM hits: `@tanstack/react-router`, `-devtools`,
  `router-plugin` had malicious releases (MAL-2026-3465/3466/3477, versions 1.169.5 / 1.169.8).
  Ollama's `app/ui/app/package-lock.json` locks **1.120.20** → not affected (OSV: no MAL for that
  version). LOW: official `ollama.com/install.ps1` installer.
- License: code MIT → commercial **yes**. Weights `Qwen/Qwen3-8B`, `Qwen/Qwen3-4B`:
  Apache-2.0, safetensors only, not gated → commercial **yes**. (Ollama serves quantized GGUF
  builds of the same weights from its registry — same license.)
- Install plan: official Windows installer (winget `Ollama.Ollama`); server listens on
  `127.0.0.1:11434` only. Models via `ollama pull qwen3:8b` (~5 GB) and optionally `qwen3:4b`
  (~2.5 GB) for the lite profile. Keep `OLLAMA_HOST` on localhost.
- How we may use it: **separate local service over HTTP** (provider talks to its REST API).
