---
name: add-provider
description: Add a new model or service (LLM, TTS, image, video, ASR, music, composer) as a provider adapter, license-checked. Use when the user wants to try, add or swap a model or API (e.g. "thêm model X", "đổi TTS sang Y", "dùng API Z").
---

# Add a provider

Order matters: **license before code.**

1. **Identify** the exact component: official repo / model card URL, the exact weights
   variant, and whether it runs locally or as a cloud API.
2. **License check** — read the license at the official source (code AND weights; for APIs,
   the terms of service on commercial use and output ownership). Look for: non-commercial
   clauses, revenue thresholds, attribution, territorial limits, use restrictions, GPL
   obligations, training-data licenses passed through. If unsure, set `commercial = "unknown"`.
3. **Register** it in `registry/licenses.toml` (quote keys containing dots). Set
   `verified = true` only if you actually read the full text at `source`; add the date in `notes`.
4. **Tell the user** the license verdict in Vietnamese before writing the adapter. If it is
   `no` or `unknown`, say it can only be used in dev mode and ask whether to continue.
5. **Adapter** in `backend/src/shortvid/providers/<kind>_<name>.py`:
   - class with `info: ClassVar[ProviderInfo] = ProviderInfo(kind, id, license_id=<registry id>, min_vram_gb=..., local=...)`
   - implement the matching Protocol from `shortvid/core/providers.py`
   - decorate with `@register`
   - heavy imports (torch, etc.) inside methods or `__init__`, so importing the module is cheap
   - add its pip dependency as an optional group in `backend/pyproject.toml`
6. **Tests**: a unit test that does not need the GPU or network (mock the model call);
   optionally an integration test marked/skipped when the model is not installed.
7. **Profile**: put it in the right `configs/profiles/*.toml` only if the user agrees.
8. Run tests + `shortvid license-check`. Update `CHANGELOG.md`.
9. Never download weights or install packages without the user's go-ahead (state size).
