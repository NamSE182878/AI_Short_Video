# AI Short Video

Tạo video ngắn tự động bằng AI: **nhập ý tưởng → nhận video hoàn chỉnh.**

- Đổi model dễ dàng (local hoặc cloud) qua file cấu hình
- Tự thích ứng theo cấu hình máy (tier lite / standard / pro / cloud)
- Đa lĩnh vực nội dung qua gói mẫu (template)
- Có cổng kiểm tra giấy phép để thương mại hóa hợp pháp

> Trạng thái: **Phase 0 — nền móng.** Chưa tạo được video. Xem [docs/ROADMAP.md](docs/ROADMAP.md).

## Bắt đầu nhanh

Yêu cầu: [uv](https://docs.astral.sh/uv/) (tự tải Python 3.12 cho dự án).

```powershell
cd backend
uv sync --extra dev                                    # tạo môi trường
uv run shortvid doctor                                 # kiểm tra máy, gợi ý tier
uv run shortvid license-check --mode commercial        # kiểm tra giấy phép
uv run pytest                                          # chạy test
```

## Tài liệu

- [Roadmap](docs/ROADMAP.md)
- [Kiến trúc](docs/ARCHITECTURE.md)
- [Quyết định kiến trúc (ADR)](docs/adr/)
- [Chính sách giấy phép](docs/legal/LICENSE_POLICY.md)

## Cấu trúc

```
backend/     Python engine (core + providers + CLI; API ở Phase 2)
frontend/    Giao diện (Phase 3)
configs/     profiles/ (model theo tier), templates/ (gói nội dung)
registry/    licenses.toml — sổ đăng ký giấy phép
docs/        roadmap, kiến trúc, ADR, pháp lý
.claude/     skills tự động hóa cho Claude Code
```

## Bản quyền

Proprietary — bản quyền thuộc chủ dự án. Không phân phối khi chưa được phép.
