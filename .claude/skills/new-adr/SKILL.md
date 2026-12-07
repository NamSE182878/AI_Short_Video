---
name: new-adr
description: Record an architecture decision as a numbered ADR in docs/adr/. Use when a significant technical choice is made or changed (framework, storage, model strategy, packaging, API design), or when the user says "ghi lại quyết định".
---

# New ADR

1. Find the highest number in `docs/adr/` and use the next one, zero-padded to 4 digits.
2. File name: `NNNN-short-kebab-title.md`. Write it in Vietnamese with this template:

```markdown
# ADR-NNNN: <Tiêu đề>

- Trạng thái: Proposed | Accepted | Superseded by ADR-XXXX
- Ngày: YYYY-MM-DD

## Bối cảnh
<vấn đề, ràng buộc, các lựa chọn đã cân nhắc>

## Quyết định
<chọn gì, cụ thể>

## Hệ quả
<được gì, mất gì, việc phải làm tiếp>
```

3. Status is `Proposed` until the user agrees, then `Accepted`.
4. If it replaces an older ADR, set the old one's status to `Superseded by ADR-NNNN`
   (the only edit allowed to an accepted ADR).
5. Update `docs/ARCHITECTURE.md` if the decision changes what it describes.
