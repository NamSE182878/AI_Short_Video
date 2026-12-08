---
paths:
  - "backend/src/shortvid/providers/**"
  - "configs/profiles/**"
  - "registry/licenses.toml"
---

# Rules for providers, profiles and the license registry

- Follow `/add-provider`: vetting report → license entry → adapter → test → profile.
- `info.license_id` must exist in `registry/licenses.toml`; weights and runtime are separate entries.
- Heavy imports (torch, transformers, etc.) inside methods/`__init__`, never at module top.
- No network calls or model downloads at import time.
- Unit tests must not need a GPU or network (mock the model); integration tests skip when the
  model is not installed.
- After editing a profile or the registry, run `uv run shortvid license-check`.
