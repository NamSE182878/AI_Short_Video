# ADR-0002: Kiến trúc pipeline + provider dạng plugin

- Trạng thái: Accepted
- Ngày: 2026-12-08

## Bối cảnh

Yêu cầu: đổi được model để nâng chất lượng, chạy local lẫn cloud, đa lĩnh vực nội dung,
phù hợp nhiều cấu hình máy. Model AI thay đổi rất nhanh; gắn chặt vào một model sẽ phải viết lại.

## Quyết định

1. **Backend Python** (hệ sinh thái AI), **frontend tách rời** giao tiếp qua API.
2. **Core** chỉ chứa data model + interface (`typing.Protocol`), chỉ dùng stdlib.
3. Mỗi model/dịch vụ là một **provider adapter** đăng ký vào `ProviderRegistry`.
4. Lựa chọn provider nằm trong **profile TOML** theo tier phần cứng; nội dung theo
   **template TOML**. Không hard-code model trong code.
5. Monorepo: `backend/`, `frontend/`, `configs/`, `registry/`, `docs/`.

## Hệ quả

- Thêm model mới = viết 1 adapter + 1 mục giấy phép + sửa profile.
- Core test được nhanh, không cần GPU.
- Cần kỷ luật: không để code provider rò rỉ vào core.
