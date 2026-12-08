---
paths:
  - "backend/src/shortvid/core/**"
---

# Rules for `shortvid.core`

- Standard library only. No third-party imports, no imports from `shortvid.providers`,
  `shortvid.api` or `shortvid.devtools`.
- Data contracts are dataclasses; interfaces are `typing.Protocol`.
- Changing a contract or Protocol is a breaking change for every provider: update all
  adapters and tests in the same change, and add a CHANGELOG entry.
- Every public function has a test in `backend/tests/`.
