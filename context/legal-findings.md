# Phát hiện pháp lý / giấy phép quan trọng

_Cập nhật: 2026-12-08. Sàng lọc rủi ro, không phải tư vấn pháp lý._

- **Code license ≠ weights license ≠ training-data license.** Ví dụ VieNeu: code + weights
  Apache-2.0 nhưng dữ liệu huấn luyện v1 CC-BY-NC → chưa được coi là thương mại.
- **GPL trong chuỗi phụ thuộc:** espeak-ng (qua Kokoro/misaki), underthesea, piper, ComfyUI →
  chạy thành tiến trình riêng, không nhúng vào app đóng gói.
- **FunASR model license:** bắt buộc ghi công, tự chấm dứt khi "bôi nhọ", Alibaba có thể tự sửa
  điều khoản.
- **ComfyUI custom nodes** là rủi ro mã độc lớn nhất của hệ sinh thái → quét từng node.
- **Kênh mạng xã hội bật kiếm tiền = thương mại** (quan trọng cho nhãn quyền sử dụng).
- **Giọng nói là dữ liệu cá nhân** (có thể là sinh trắc học) → cần đồng ý rõ ràng.
- Chi tiết từng repo: `docs/legal/vetting/`.
- **Quy tắc nhãn từng video (2026-12-09, bước 1.11):** `conditional` → 🟢 *có điều kiện*
  (khớp `context/voice-strategy.md`: VieNeu = 🟢 có điều kiện); điều kiện GPL của **phần mềm
  chạy trên máy** (FFmpeg, ComfyUI, gói Python) chỉ ràng buộc việc phân phối phần mềm, không
  ràng buộc video → không tính là điều kiện của video. Model giả có `test_only = true` → 🔴.
  Lưu ý: `vieneu-tts-v1`/`v2` đang `conditional` dù ghi chú nói "chưa được dùng thương mại" —
  nếu sau này cho chọn, nên hạ xuống `unknown` để nhãn ra 🔴.
