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
  luyện không công khai.
- Tốc độ đọc đo được: 3,84 từ (tiếng)/giây.

## Con đường thương mại
1. **Ngay bây giờ:** dùng VieNeu v3 Turbo cho cả thương mại; ghim bản 3.8.7 và lưu bản chụp
   model card (roadmap 1.12).
2. **Dự phòng thương mại:** provider TTS cloud trả phí có giọng vi-VN (Phase 5).
3. **Giọng riêng (tùy chọn, dài hạn):** chủ dự án thu âm giọng thật (hoặc thuê người có hợp đồng),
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
- Giọng do người dùng tự tạo từ **chính giọng của họ** (hoặc giọng có hợp đồng đồng ý) thì audio
  làm ra dùng kiếm tiền được theo điều khoản VieNeu (model card: nhân bản giọng người khác là
  trách nhiệm của người dùng). Dự án không bán phần mềm nên không cần model nền "sạch" riêng.

## Quyết định của chủ dự án (2026-12-08)

- **Giữ VieNeu v3 Turbo cho thương mại.** Ghim `vieneu` 3.8.7 và lưu bản chụp model card
  (có ngày + hash) làm bằng chứng điều khoản (roadmap 1.12).
- **Không gửi email xin xác nhận tác giả** — đã bỏ việc này. (ADR-0004 còn ghi "chờ tác giả xác
  nhận bằng văn bản"; ADR đã Accepted nên không sửa, ghi chú này thay thế ý đó.)
- **Giọng riêng / giọng thương hiệu là tùy chọn**, không bắt buộc: là tính năng người dùng có thể
  dùng nếu muốn, và là phương án dự phòng. Chỉ làm khi: điều khoản VieNeu thay đổi/bị rút, hoặc
  muốn giọng thương hiệu riêng cho kênh/video. Lý do giữ phương án: lời cho phép nằm
  trên model card (chưa phải hợp đồng, tác giả có thể sửa) và dữ liệu huấn luyện không công
  khai; mọi người dùng VieNeu có cùng 25 giọng (không khác biệt); phụ thuộc một tác giả; giọng
  thương hiệu giúp kênh/video khác biệt.
- **Không train** ASR hay nhạc. LoRA cho ảnh và fine-tune LLM viết kịch bản chỉ là ý tưởng tùy
  chọn về sau.
- Cải tiến chất lượng giọng đọc (chọn giọng theo thể loại, chuẩn hóa số/ngày/viết tắt, nghỉ giữa
  cảnh, tốc độ) nằm ở roadmap Q.5–Q.7.
