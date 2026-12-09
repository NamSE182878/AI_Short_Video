# Kịch bản mẫu (few-shot, roadmap Q.3)

Mỗi file là một kịch bản mẫu cho template cùng tên thư mục (`default/`, `education/`).
Prompt đưa `examples` mẫu (số này đặt trong `[script]` của template) cho AI học giọng văn.
AI không chép nội dung của mẫu.

- `status = "approved"`: chủ dự án đã đọc và duyệt. Mẫu duyệt được ưu tiên.
- `status = "draft"`: bản nháp, chưa duyệt. Vẫn được dùng khi chưa đủ mẫu đã duyệt.
- Mỗi cảnh viết đúng `sentences_per_scene` câu.
- Mẫu phải qua được kiểm tra kịch bản: không cụm cấm, không giọng AI, đúng độ dài. Có test
  kiểm tra điều này.
- **Không viết mẫu trùng chủ đề với bộ đo** `configs/eval/ideas.toml`, nếu không thì kết quả
  đo bị "học tủ".
- Chỉ dùng sự thật chắc chắn. Mẫu sai thì AI học theo cái sai.
