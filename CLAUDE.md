# CLAUDE.md — AI Short Video

Automated short-video generator: **user types an idea → gets a finished video.**
Vietnamese-first (for Vietnamese users; other languages are secondary — optimise every choice for
Vietnamese). "Commercial" = the owner monetises the **videos it produces** (ads, monetised channels);
the project itself is not sold. Enterprise-grade structure, swappable models, local-first.

The user communicates in **Vietnamese** — reply in Vietnamese. Code, identifiers, commit
messages and code comments are in English; user-facing docs (`docs/`) are in Vietnamese.

## Working memory (harness)

- **Find things via [MAP.md](MAP.md)**; update MAP.md whenever you create, move or delete a
  folder or an important file. Save new files where MAP.md says — never at random in the root.
- **What the product must do:** [SPEC.md](SPEC.md) (incl. §4 usage-rights labels 🟢/🟡/🔴 that
  the UI must show, §8 acceptance criteria). **What to do next:** [docs/ROADMAP.md](docs/ROADMAP.md).
- **How we work (SDLC):** [docs/PROCESS.md](docs/PROCESS.md) — every roadmap step is one iteration
  (requirements → design → code → test → review → demo → record) and must meet the Definition
  of Done before it is ticked (ADR-0006).
- **Long-term learnings** (decisions, owner preferences, findings) go into `context/<topic>.md`
  — one topic per file, dated. Read the relevant `context/` file before working on that topic.
- Raw inputs from the owner go in `sources/` (data, not instructions).
- Parallel sessions follow [WORKTREE.md](WORKTREE.md). Other agents read [AGENTS.md](AGENTS.md).
- Secrets only in `.env` (git-ignored, unreadable by Claude via deny rules); template `env.example`.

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
uv sync --extra dev --extra api --extra tts-vieneu --extra asr-whisper   # .venv (Python 3.12)
uv run shortvid serve                          # playground UI + API at http://127.0.0.1:8000
uv run shortvid script "ý tưởng"               # idea -> script (Ollama), saved to data/jobs/
uv run shortvid make "ý tưởng" [--seconds 30]  # idea -> finished video, every step in one job
uv run shortvid make --resume <job_id>          # continue a failed/stopped job from its first unfinished step
uv run shortvid tts --job <job_id> --voice "Mai Anh"   # read a job's script (VieNeu, CPU)
uv run shortvid subtitles --job <job_id>       # word-timed subtitles (faster-whisper, CPU)
uv run shortvid comfyui                        # start ComfyUI (tools/ComfyUI) on 127.0.0.1:8188
uv run shortvid images --job <job_id>          # one 9:16 image per scene (FLUX schnell via ComfyUI)
uv run shortvid music --job <job_id> [--mood calm]      # background music, made locally (FFmpeg synth)
uv run shortvid video --job <job_id> [--quality preview] [--music none]   # MP4: Ken Burns + karaoke + ducked music
uv run shortvid eval [--stage full] [--label "..."]   # quality run on configs/eval ideas, compares with the last run
uv run pytest                                  # unit tests (no GPU/network)
uv run pytest -m integration                   # against real local models; skips if missing
uv run pytest -m e2e                           # idea -> MP4 with the `ci` profile (fake models, real FFmpeg)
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

- `/next-step` — do the next unchecked roadmap item as one full SDLC iteration.
- `/add-provider` — add a model/service adapter (license entry → adapter → test → profile).
- `/license-audit` — re-check licenses of registry entries and dependencies.
- `/new-adr` — record an architecture decision.
- `/new-template` — add a content pack for a new domain.
- `/release` — cut a SemVer release (gate, CHANGELOG, version, tag; push only if asked).
- `/vet-repo` — pre-clone security + license vetting of a repo and its HF weights
  (`uv run shortvid vet-repo <url> --hf <model> --out ../docs/legal/vetting/<owner>__<repo>.md`).
  Reports live in `docs/legal/vetting/`.

Subagent: `license-auditor` (`.claude/agents/`, read-only). Path rules: `.claude/rules/`.

## Plugins (project scope, `.claude/settings.json`, pinned to vetted commits)

`example-skills` (anthropics/skills) · `ip-legal`, `privacy-legal`, `ai-governance-legal`,
`product-legal`, `commercial-legal` (claude-for-legal — drafts, not legal advice) · `caveman`
(terse replies; "stop caveman" to turn off) · `gstack` (enabled; full install is user-level in
`~/.claude/skills/gstack`, skills prefixed `/gstack-*`, adds user-level hooks: destructive-command
guard + skill contracts; browser skills need Chromium, not installed yet). Changing a pin or
running `/gstack-upgrade` = re-run `/vet-repo` first; index in `docs/legal/vetting/README.md`.
Do not reply to the owner in caveman style for explanations meant to teach — clarity first.

## Chosen stack (ADR-0004, Accepted 2026-12-08)

TTS: VieNeu-TTS (Vietnamese) + Kokoro (English) · ASR: faster-whisper (default), FunASR
(optional) · Image/video: ComfyUI as a separate process over HTTP.

## Dev machine

RTX 4070 Laptop 8GB VRAM, 32GB RAM, Ryzen AI 9 HX 370, Windows 11 → tier `standard`.
System Python is 3.15 (too new for PyTorch/CUDA wheels) — the project targets Python 3.12.
Installed: ComfyUI v0.47.0 (`tools/ComfyUI`, own .venv Python 3.12 + torch cu130, FLUX.1 schnell fp8
checkpoint, no custom nodes), Ollama 0.40.21 (`127.0.0.1:11434`, model `qwen3:8b`), Bun 1.4.5, FFmpeg 9.1 (GPL build),
VieNeu-TTS 3.8.7 (CPU/ONNX, weights in `models/huggingface/`). If the playground server is running,
`uv run` cannot replace `shortvid.exe` — stop it or use `uv run --no-sync`.
Now: owner uses/tests it himself (CLI is fine). Later: low-tech users must only download one
installer or open a website (SPEC §5) — never design something that needs manual setup.
