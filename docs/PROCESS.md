# Quy trình phát triển (SDLC) — AI Short Video

> Mô hình: **Agile lặp và tăng dần (iterative & incremental)**, làm theo lát cắt dọc
> ([ADR-0005](adr/0005-vertical-slices-and-data-storage.md),
> [ADR-0006](adr/0006-iterative-sdlc.md)). Mỗi bước roadmap là **một vòng SDLC thu nhỏ**.
> Cả chủ dự án, Claude và các agent khác đều làm theo file này.

## 1. Các giai đoạn và tài liệu đi kèm

| # | Giai đoạn | Câu hỏi | Tài liệu / công cụ | Người quyết |
|---|---|---|---|---|
| 1 | Lập kế hoạch | Làm gì, theo thứ tự nào? | [ROADMAP.md](ROADMAP.md), `context/product-decisions.md` | Chủ dự án |
| 2 | Phân tích yêu cầu | Phải đạt gì, khi nào coi là xong? | [SPEC.md](../SPEC.md) §8 tiêu chí nghiệm thu | Chủ dự án duyệt |
| 3 | Thiết kế | Làm thế nào? | [ARCHITECTURE.md](ARCHITECTURE.md), `docs/adr/`, `.claude/rules/` | ADR khi quyết định lớn |
| 4 | Lập trình | Viết code | skill `/next-step`, `/add-provider`; quy tắc tầng | Claude / dev |
| 5 | Kiểm thử | Có chạy đúng không? | [§4 kế hoạch kiểm thử](#4-kế-hoạch-kiểm-thử), CI | Tự động + chủ dự án thử trên giao diện |
| 6 | Triển khai / phát hành | Giao cho người dùng | skill `/release`, `CHANGELOG.md`, tag git | Chủ dự án |
| 7 | Vận hành & bảo trì | Lỗi, cập nhật, model mới | GitHub Issues, `/license-audit`, `/vet-repo` | Chủ dự án |
| ∞ | Bảo mật & pháp lý (xuyên suốt) | Có an toàn, hợp pháp không? | `/vet-repo`, `registry/licenses.toml`, nhãn 🟢/🟡/🔴 | Không được bỏ qua |

## 2. Một vòng lặp = một bước roadmap

```
 Kế hoạch ──► Yêu cầu ──► Thiết kế ──► Code ──► Kiểm thử ──► Review ──► Demo ──► Ghi lại
 (chọn bước)  (tiêu chí   (ADR nếu    (nhánh   (unit +     (/gstack-  (chủ dự   (roadmap,
              nghiệm thu)  cần)        riêng)   tích hợp)   review)    án thử)   CHANGELOG)
```

1. **Kế hoạch:** lấy bước `[ ]` đầu tiên trong ROADMAP (hoặc bước chủ dự án chỉ định).
2. **Yêu cầu:** viết hoặc đọc **tiêu chí nghiệm thu** của bước đó trong SPEC §8. Chưa có thì
   viết trước khi code, và hỏi chủ dự án nếu cần quyết định.
3. **Thiết kế:** ghi ADR nếu đổi kiến trúc, thêm công nghệ mới, hoặc đổi cách lưu dữ liệu.
4. **Code:** trên nhánh `<loại>/<mô-tả>` (xem [WORKTREE.md](../WORKTREE.md)); theo quy tắc tầng.
5. **Kiểm thử:** thêm test unit; chạy test tích hợp với model thật nếu bước đó gọi model.
6. **Review:** `/gstack-review` (hoặc `/code-review`) trên diff trước khi merge.
7. **Demo:** chủ dự án thử trên **phòng thử nghiệm** (`uv run shortvid serve`).
8. **Ghi lại:** tick ROADMAP, thêm dòng vào nhật ký roadmap và `CHANGELOG.md`.

## 3. Định nghĩa "Xong" (Definition of Done)

Một bước roadmap chỉ được tick `[x]` khi **tất cả** đều đúng:

- [ ] Có tiêu chí nghiệm thu trong SPEC §8 và đã đạt.
- [ ] `uv run ruff check .` và `uv run ruff format --check .` sạch.
- [ ] `uv run pytest` xanh; có test mới cho code mới (core: mọi hàm public).
- [ ] Test tích hợp liên quan đã chạy trên máy dev (`uv run pytest -m integration`), hoặc ghi rõ
      vì sao bỏ qua.
- [ ] `uv run shortvid license-check` không có ERROR; thành phần mới đã có trong sổ giấy phép
      (và báo cáo `/vet-repo` nếu là repo/model bên ngoài).
- [ ] Dùng được từ CLI **và** từ phòng thử nghiệm (nếu bước có phần người dùng thấy được).
- [ ] Đã review diff.
- [ ] Đã cập nhật ROADMAP, CHANGELOG, MAP.md (nếu thêm/xóa file quan trọng), ADR (nếu có).
- [ ] Không có secret, file model hay dữ liệu người dùng trong commit.

## 4. Kế hoạch kiểm thử

| Tầng | Chạy khi | Cần gì | Lệnh |
|---|---|---|---|
| **Unit** | Mỗi lần sửa, trong CI | Không GPU, không mạng (model giả) | `uv run pytest` |
| **Tích hợp** | Trước khi tick một bước có gọi model | Model thật trên máy dev; tự bỏ qua nếu thiếu | `uv run pytest -m integration` |
| **End-to-end** | Trước mỗi bản phát hành (từ bước 1.10) | Pipeline đầy đủ, provider giả trong CI, thật trên máy dev | `uv run pytest -m e2e` |
| **Chất lượng** | Khi đổi model, prompt, template (roadmap Q.1–Q.9) | Bộ ý tưởng mẫu `configs/eval/ideas.toml`; model thật | `shortvid eval [--stage full]` (hướng dẫn `docs/guides/quality-eval.md`) |
| **Thủ công** | Cuối mỗi vòng | Phòng thử nghiệm | `uv run shortvid serve` |

Quy ước: test unit **không bao giờ** gọi mạng hoặc model thật. Test tích hợp đánh dấu
`@pytest.mark.integration` và tự `skip` khi không có dịch vụ.

## 5. Nhánh, commit và review

- `main` luôn chạy được. Việc mới làm trên nhánh `feat/…`, `fix/…`, `docs/…`, `chore/…`.
- Commit theo kiểu: một ý một commit, tiêu đề tiếng Anh dạng mệnh lệnh ("Add …", "Fix …").
- Khi có GitHub: mở Pull Request theo mẫu `.github/pull_request_template.md`; CI xanh mới merge.
- Hiện tại một người làm: được commit thẳng vào `main` khi chủ dự án yêu cầu, nhưng vẫn phải
  qua Definition of Done.

## 6. Phiên bản và phát hành

- **SemVer** `MAJOR.MINOR.PATCH`. Giai đoạn `0.x`: mỗi Phase xong = tăng MINOR
  (Phase 1 → `v0.1.0`), sửa lỗi = tăng PATCH.
- Phiên bản ghi ở `backend/pyproject.toml` và `backend/src/shortvid/__init__.py`.
- Phát hành bằng skill `/release`: kiểm tra Definition of Done cho mọi bước trong bản,
  `license-check --mode commercial` (ghi rõ chặn gì), test đầy đủ, chuyển mục `Unreleased`
  trong CHANGELOG thành phiên bản mới, tạo tag `vX.Y.Z`. **Push và tạo GitHub Release chỉ khi
  chủ dự án đồng ý.**
- Môi trường: `dev` (máy chủ dự án) → `beta` (người thử, từ Phase 5) → `production`.

## 7. Vận hành và bảo trì

- **Báo lỗi / đề xuất:** GitHub Issues theo mẫu trong `.github/ISSUE_TEMPLATE/`.
- **Mức ưu tiên:** P0 mất dữ liệu / lỗ hổng bảo mật / vi phạm giấy phép → sửa ngay, bản PATCH;
  P1 tính năng chính hỏng → bản kế tiếp; P2 còn lại → đưa vào roadmap.
- **Định kỳ:** `/license-audit` trước mỗi bản phát hành; quét lại `/vet-repo` khi nâng phiên bản
  bất kỳ repo/model bên ngoài; cập nhật phụ thuộc bằng `uv lock --upgrade` rồi chạy đủ test.
- **Model mới:** thêm qua `/add-provider` (giấy phép trước), so sánh bằng bộ ý tưởng mẫu rồi mới
  đổi trong profile.
- **Từ Phase 5:** báo lỗi tự động chỉ khi người dùng đồng ý (opt-in), không gửi nội dung video.

## 8. Vai trò

| Vai trò | Ai | Trách nhiệm |
|---|---|---|
| Product owner | Chủ dự án | Duyệt SPEC, roadmap, ADR; thử demo; quyết định phát hành |
| Dev | Claude (phiên chính) | Làm từng vòng theo §2, giữ Definition of Done |
| Reviewer | `/gstack-review`, `/code-review` | Review diff trước merge |
| Kiểm soát pháp lý | agent `license-auditor`, `/vet-repo` | Chặn thành phần không rõ giấy phép |
