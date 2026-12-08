# ADR-0004: Bộ công cụ model ban đầu

- Trạng thái: Accepted (chủ dự án duyệt 2026-12-08)
- Ngày: 2026-12-08

## Bối cảnh

Chủ dự án chọn: TTS **Kokoro** + **VieNeu-TTS** (tiếng Việt), STT **faster-whisper** hoặc
**FunASR**, sinh ảnh/video bằng **ComfyUI** (2D/3D). Đã quét bằng `/vet-repo`, báo cáo trong
`docs/legal/vetting/`.

## Quyết định

| Bước | Công cụ | Cách tích hợp | Thương mại |
|---|---|---|---|
| TTS tiếng Việt | VieNeu-TTS (ưu tiên v2/v3-Turbo) | provider Python, venv riêng | **conditional** — dữ liệu huấn luyện v1 là CC-BY-NC; chờ tác giả xác nhận bằng văn bản |
| TTS tiếng Anh | Kokoro-82M | tiến trình riêng (vì espeak-ng GPL) | yes (model) / conditional (espeak-ng) |
| STT | faster-whisper (mặc định) | import thư viện | yes |
| STT (tùy chọn) | FunASR | import thư viện | conditional — giấy phép model riêng, phải ghi công |
| Ảnh/video | ComfyUI | server riêng, gọi HTTP API trên localhost | conditional (GPL-3.0); từng custom node và model quét riêng |

Mọi provider đi qua interface trong `shortvid.core.providers`, nên có thể thay sau này.

## Hệ quả

- Chế độ dev chạy được ngay. Chế độ commercial bị chặn cho tới khi giải quyết giấy phép TTS
  tiếng Việt (VieNeu) — việc phải làm trước Phase 6.
- Mỗi custom node / workflow / checkpoint ComfyUI cần mục riêng trong `registry/licenses.toml`.
- Cần ADR riêng trước Phase 5 về cách phân phối ComfyUI (người dùng tự cài hay đóng gói kèm).
