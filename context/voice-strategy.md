# Chiến lược giọng đọc tiếng Việt

_Cập nhật: 2026-12-08 — chủ dự án đã duyệt_

## Vấn đề
Chưa có giọng tiếng Việt local nào chắc chắn được dùng thương mại. VieNeu-TTS ghi Apache-2.0
nhưng v1 huấn luyện trên dữ liệu CC-BY-NC; v2/v3 không đọc được giấy phép dữ liệu.

## Cập nhật 2026-12-08 (bước 1.3)
- Dùng **VieNeu v3 Turbo** qua gói `vieneu` 3.8.7, chạy CPU (ONNX) — không chiếm GPU của Ollama,
  không chạy code tải từ Hugging Face. 45 giây audio tạo trong ~15 giây.
- Model card v3 Turbo nay **ghi rõ** 25 giọng có sẵn + audio tạo ra được dùng thương mại/kiếm
  tiền, người cho mượn giọng đã đồng ý → nhãn 🟢 có điều kiện. Rủi ro còn lại: dữ liệu huấn
  luyện không công khai. Vẫn nên xin xác nhận bằng văn bản trước khi bán.
- Tốc độ đọc đo được: 3,84 từ (tiếng)/giây.

## Con đường thương mại
1. **Ngay bây giờ (dev):** dùng VieNeu. Chủ dự án tự hỏi tác giả (pnnbao97) về quyền thương mại.
2. **Dự phòng thương mại:** provider TTS cloud trả phí có giọng vi-VN (Phase 5).
3. **Giọng riêng (dài hạn):** chủ dự án thu âm giọng thật (hoặc thuê người có hợp đồng),
   fine-tune từ model nền sạch (`neuphonic/neutts-air`, Apache-2.0 — cần xác minh dữ liệu
   huấn luyện), dùng lại code fine-tune Apache-2.0 của VieNeu nhưng **không** dùng dữ liệu NC.

## Tạo giọng cho người dùng — 3 mức
| Mức | Mẫu | Train | Tier |
|---|---|---|---|
| Nhanh | 5–30 giây | Không (zero-shot) | mọi máy |
| Tiêu chuẩn | 10–30 phút | LoRA, ~15–60 phút | standard+ |
| Chuyên sâu | 2–10 giờ | đầy đủ, giờ–ngày | pro/cloud |

- Mức Nhanh rủi ro mạo danh cao nhất → **chỉ thu âm trực tiếp trong app**, đọc câu ngẫu nhiên.
- Mọi mức: đồng ý điều khoản, lưu bằng chứng đồng ý, cho xóa, watermark âm thanh, nhãn AI.
- Cả 3 mức dùng chung **một model nền sạch** thì mới bán được.
