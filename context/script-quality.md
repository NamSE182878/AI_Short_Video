# Chất lượng kịch bản — điều đã học

_Cập nhật: 2026-12-09 (roadmap Q.2)_

## Lỗi thấy ở mốc đo đầu (Q.1, Qwen3 8B, 10 ý tưởng)

- Kịch bản **ngắn hơn yêu cầu** (phở bò 45 s chỉ ~24 s, quán cà phê 30 s ~22 s), câu chung
  chung, lặp ý ("không gian ấm cúng", "lý tưởng để thư giãn").
- Mở đầu sáo rỗng: "Bạn có biết…?", "Bạn muốn…?"; kết nhạt: "Hãy thử ngay hôm nay".
- **Sai sự thật** ở chủ đề lịch sử (Bạch Đằng 938: không nhắc Ngô Quyền, cọc gỗ, thủy triều;
  gọi "quân Tàu"), một ý lặp qua nhiều cảnh.
- Mô tả hình có chữ tiếng Việt có dấu, chi tiết sai thời đại (quốc kỳ hiện đại năm 938).

## Ý kiến tham khảo (ChatGPT + Gemini, hỏi cùng một câu ngày 2026-12-09)

Hai bên gần như đồng ý:

- Model 8B làm theo **quy tắc định lượng** tốt hơn lời khuyên chung chung ("viết hấp dẫn").
  Cho **số cảnh cố định, mỗi cảnh đúng 2 câu** (đếm câu dễ hơn đếm từ), câu 2 chứa chi tiết cụ
  thể; thiếu độ dài thì thêm nguyên nhân/ví dụ/hệ quả, không thêm tính từ.
- Cấu trúc có tỉ lệ: mở đầu ~10%, vấn đề/bối cảnh ~15%, nội dung chính ~50%, điểm nhấn ~15%,
  kết ~10%. Kiến thức: nguyên nhân → diễn biến → kết quả → ý nghĩa.
- Kiểu mở đầu tự nhiên: đi thẳng vấn đề, phá hiểu lầm, tình huống, tương phản, kể chuyện, câu
  hỏi cụ thể.
- Danh sách cụm cấm (mở đầu, tính từ rỗng, chuyển ý máy móc, kết nhạt, kêu gọi like).
- Chống bịa: bắt model liệt kê **sự thật cốt lõi trước** (`key_facts`); ChatGPT lưu ý tốt nhất
  là dữ kiện đến từ nguồn tin cậy bên ngoài, không dựa vào model 8B tự kiểm chứng → hướng sau
  (Q.3/Q.4 hoặc 4.5).
- Mô tả hình: công thức chủ thể + hành động + nơi chốn + thời đại + góc máy; giữ nhân vật nhất
  quán; khóa thời đại; không chữ, không cờ.
- Cả hai khuyên **kiểm tra bằng code** thay vì chỉ dặn trong prompt.

**Không lấy:** mẫu mở đầu của Gemini kiểu "90% người Việt…", "Mất oan 500 nghìn…" — là số liệu
bịa, trái quy tắc "không bịa số liệu".

## Thử nghiệm Q.2 (đo bằng `shortvid eval`, 10 ý tưởng, Qwen3 8B)

| Lần | Thay đổi | Đạt | Lệch độ dài | Số lần viết | Cảnh báo |
|---|---|---|---|---|---|
| mốc | trước Q.2 | 80% | 16,3% | 2,6 | 1 |
| v1 | template mới, chỉ dặn trong prompt ("đúng 7 cảnh, mỗi cảnh 2 câu") | 40% | 22,5% | 2,7 | 0,1 |
| v2 | ép số cảnh + 2 câu/cảnh + độ dài câu (min/maxLength) bằng schema | 90% | 10,1% | 1,8 | 5,4 |
| v3 | bỏ min/maxLength, tự thêm dấu chấm cuối câu | 90% | 12,4% | 1,8 | 0 |

- **v1 kém hơn mốc:** model 8B bỏ qua "2 câu/cảnh", chỉ viết 1 câu (~13 từ) → kịch bản ngắn;
  khi được bảo viết dài thêm thì trả lại y nguyên độ dài. Dặn bằng lời không đủ.
- **Ép bằng schema JSON** (Ollama chuyển schema thành ngữ pháp llama.cpp, hỗ trợ
  `minItems`/`maxItems`) thì model luôn viết đúng số cảnh, số câu → đủ dài.
- **Đừng ép độ dài chuỗi** (`minLength`/`maxLength`): model bị cắt giữa từ ("lịch史", "Bạn
  muốn nghỉ ng") hoặc độn rác ("ngược lại'],"). Con số v2 trông tốt nhưng nội dung hỏng — phải
  **đọc kịch bản**, không chỉ nhìn số.
- Câu trong danh sách hay thiếu dấu chấm → ghép lại thành một câu dài, giọng đọc không ngắt.
- Còn lại sau Q.2: **sai sự thật** (Bạch Đằng: "thả gỗ lợp thành phao" thay vì cọc gỗ + thủy
  triều; quán cà phê: "đậu nành rang"), đôi khi bịa tên quán. Template không sửa được → cần
  nguồn sự thật bên ngoài hoặc model lớn hơn / tự chấm (Q.4, 4.5).

## Quyết định (Q.2)

- Template có `[[script.sections]]` (tỉ lệ), `sentences_per_scene`, `hooks`, `ending`,
  `banned_phrases`, `key_facts`, `forbid_repeats`, `audience`, `[visuals] rules`. Code tính kế
  hoạch cảnh và ép số cảnh/số câu bằng schema JSON.
- Cụm cấm = lỗi **chặn** trong kiểm tra 1.2 (AI viết lại). Mô tả hình tự bỏ dấu trước khi gửi
  model ảnh.
- **Ví dụ trong template không được trùng chủ đề với bộ đo** (`configs/eval/ideas.toml`), nếu
  không thì đo bị "học tủ" — có test kiểm tra.
