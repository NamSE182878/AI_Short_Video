# CLAUDE.md — AI Short Video

Automated short-video generator: **user types an idea → gets a finished video.**
Commercial product goal, enterprise-grade structure, swappable models, local-first.

The user communicates in **Vietnamese** — reply in Vietnamese. Code, identifiers, commit
messages and code comments are in English; user-facing docs (`docs/`) are in Vietnamese.

## Where things are

| Path | What |
|---|---|
| `docs/ROADMAP.md` | Ordered small steps with checkboxes. Source of truth for "what next". |
| `docs/ARCHITECTURE.md` | Layers, pipeline, tiers, license gate. |
| `docs/adr/` | Architecture Decision Records (numbered). |
| `docs/legal/LICENSE_POLICY.md` | Licensing rules. |
| `registry/licenses.toml` | License registry for every model/runtime/font/asset. |
| `configs/profiles/*.toml` | Which provider per pipeline step, per hardware tier. |
| `configs/templates/*.toml` | Content packs (domain, tone, structure, visual style). |
| `backend/src/shortvid/core/` | Contracts + interfaces. **stdlib only.** |
| `backend/src/shortvid/providers/` | One adapter per model/service. |
| `backend/tests/` | Tests. |
| `frontend/` | UI (Phase 3, not started). |

## Commands (run from `backend/`)

```
uv sync --extra dev                            # create/update .venv (Python 3.12) from uv.lock
uv run pytest                                  # tests
uv run ruff check . ; uv run ruff format .     # lint + format
uv run shortvid doctor                         # hardware + recommended tier
uv run shortvid license-check [--profile standard] [--mode commercial]
```

Always go through `uv run` (never the system Python 3.15). Add deps with
`uv add --optional <group> <pkg>` so `uv.lock` stays in sync — license-check them first.
If `uv` is not found in a fresh shell, the PATH was updated by winget; restart the shell.

## Non-negotiable rules

1. **License gate first.** No model, weights, runtime, font, music or asset source enters code
   or a profile without an entry in `registry/licenses.toml`. Code license ≠ weights license.
   Never mark `verified = true` without reading the license at its official source.
   Never suggest `edge-tts`, MusicGen, FLUX.1-dev or other non-commercial weights for
   production profiles.
2. **Core stays pure.** `shortvid.core` imports only the standard library and itself. Provider
   code never leaks into core; core never imports providers.
3. **Config over code.** Changing a model = changing a profile. Adding a domain = adding a
   template. No hard-coded model names outside provider adapters and configs.
4. **CLI first.** Every feature works from the CLI before it gets an API endpoint or UI.
5. **Small steps.** One roadmap item at a time; each ends with passing tests, the roadmap
   checkbox ticked, and a `CHANGELOG.md` entry. Big decisions get an ADR.
6. **No downloads/installs without asking the user** (models are multi-GB; tools change the system).
   **Never clone or `pip install git+` a repo, or install a ComfyUI custom node, before
   running `/vet-repo` on it** and getting the user's approval of the report.
7. Do not commit or push unless the user asks.

## Skills (`.claude/skills/`)

- `/next-step` — do the next unchecked roadmap item end to end.
- `/add-provider` — add a model/service adapter (license entry → adapter → test → profile).
- `/license-audit` — re-check licenses of registry entries and dependencies.
- `/new-adr` — record an architecture decision.
- `/new-template` — add a content pack for a new domain.
- `/vet-repo` — pre-clone security + license vetting of a repo and its HF weights
  (`uv run shortvid vet-repo <url> --hf <model> --out ../docs/legal/vetting/<owner>__<repo>.md`).
  Reports live in `docs/legal/vetting/`.

## Chosen stack (user's choice, 2026-12-08 — see ADR-0004)

TTS: VieNeu-TTS (Vietnamese) + Kokoro (English) · ASR: faster-whisper (default), FunASR
(optional) · Image/video: ComfyUI as a separate process over HTTP.

## Dev machine

RTX 4070 Laptop 8GB VRAM, 32GB RAM, Ryzen AI 9 HX 370, Windows 11 → tier `standard`.
System Python is 3.15 (too new for PyTorch/CUDA wheels) — the project targets Python 3.12.
