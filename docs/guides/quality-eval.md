# Đo chất lượng video trước/sau mỗi thay đổi (`shortvid eval`)

Mục đích: khi sửa prompt, mẫu nội dung, đổi model hay giọng đọc, biết **bằng con số** là thay
đổi đó làm video tốt hơn hay kém đi — không dựa vào cảm giác (roadmap Q.1).

## Cách dùng

Chạy trong thư mục `backend/`. Ollama phải đang chạy (mức `full` cần thêm ComfyUI nếu muốn ảnh AI).

1. **Đo mốc trước khi sửa** (chỉ kịch bản, ~5–10 phút cho 10 ý tưởng):

   ```
   uv run shortvid eval --label "trước khi sửa template"
   ```

2. Sửa thứ bạn muốn (prompt, template, model…).

3. **Đo lại** — cuối lần chạy, ứng dụng tự so với lần trước cùng mức:

   ```
   uv run shortvid eval --label "template mới cho thể loại kiến thức"
   ```

   Bảng so sánh ghi từng chỉ số **↑ tốt hơn / ↓ kém đi / = như cũ** và các ý tưởng thay đổi rõ.

4. (Nên làm) **Chấm tay**: mở file `scores.toml` của lần chạy (đường dẫn in ở cuối), đọc kịch
   bản trong `jobs/<job>/script.json`, cho mỗi ý tưởng điểm 1–5 và ghi chú. Rồi so lại:

   ```
   uv run shortvid eval --compare <lần trước> <lần sau>
   ```

## Các tùy chọn

| Tùy chọn | Ý nghĩa |
|---|---|
| `--stage script` | (mặc định) chỉ viết kịch bản — nhanh, dùng khi sửa kịch bản (Q.2–Q.4) |
| `--stage full` | làm trọn video cho từng ý tưởng — chậm (~2–3 phút/ý tưởng), dùng khi sửa giọng, ảnh, nhạc |
| `--limit 3` | chỉ chạy 3 ý tưởng đầu (thử nhanh) |
| `--repeat 3` | mỗi ý tưởng chạy 3 lần rồi lấy trung bình — AI mỗi lần viết một khác, chạy nhiều lần thì kết quả đáng tin hơn |
| `--label "..."` | ghi chú lần này đo thay đổi gì |
| `--llm <id>` | thử model viết kịch bản khác |
| `--list` | xem các lần đã đo |
| `--compare A [B]` | so lần A với lần B (bỏ B = lần mới nhất) |

## Các con số nghĩa là gì

| Chỉ số | Tốt khi | Ý nghĩa |
|---|---|---|
| Kịch bản đạt kiểm tra | cao | % kịch bản qua hết kiểm tra bắt buộc (độ dài, chữ lạ…) |
| Độ dài kịch bản lệch mục tiêu | thấp | thời lượng đọc ước tính lệch bao nhiêu % so với số giây yêu cầu |
| Số lần AI viết | thấp | AI phải viết lại bao nhiêu lần mới đạt (1 = đạt ngay) |
| Cảnh báo mỗi video | thấp | câu quá dài, số cảnh lệch, ảnh tạm, phụ đề ước lượng… |
| Độ dài video lệch mục tiêu | thấp | (mức full) video thật dài hơn/ngắn hơn yêu cầu bao nhiêu % |
| Thời gian mỗi ý tưởng | thấp | bao lâu cho một kịch bản/video |
| Ý tưởng bị lỗi | thấp | số lần chạy hỏng (lỗi ghi trong `report.json`, không dừng cả bộ) |
| Điểm chấm tay | cao | trung bình điểm bạn chấm trong `scores.toml` |

Kết quả lưu ở `data/eval/<lần chạy>/` (`report.json`, `scores.toml`, các job trong `jobs/`) —
tách riêng, không hiện trong Lịch sử của phòng thử nghiệm.

## Lưu ý

- **Không sửa/xóa ý tưởng cũ** trong `configs/eval/ideas.toml`, chỉ thêm ở cuối — các lần chạy
  được so theo số thứ tự ý tưởng.
- Chênh lệch nhỏ (vài %) có thể chỉ là may rủi của AI. Muốn chắc, dùng `--repeat 2` hoặc `3`.
- Mỗi lần chạy ghi lại commit git (kèm `-dirty` nếu có sửa chưa commit) để biết đã đo code nào.
