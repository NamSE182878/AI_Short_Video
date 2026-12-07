# ADR-0001: Ghi lại quyết định kiến trúc

- Trạng thái: Accepted
- Ngày: 2026-12-08

## Bối cảnh

Dự án hướng tới chuẩn doanh nghiệp và phát triển lâu dài, có thể nhiều người (và AI agent)
cùng làm. Cần biết *vì sao* một quyết định được đưa ra.

## Quyết định

Mọi quyết định kiến trúc đáng kể được ghi thành ADR trong `docs/adr/`, đánh số tăng dần,
theo mẫu: Bối cảnh → Quyết định → Hệ quả. ADR không sửa nội dung sau khi Accepted; muốn đổi
thì viết ADR mới và đánh dấu ADR cũ là `Superseded by ADR-XXXX`.

## Hệ quả

- Skill `/new-adr` tạo ADR theo mẫu.
- Review code có thể yêu cầu ADR cho thay đổi lớn.
