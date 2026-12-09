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

## Q.2b — chống "giọng AI" tiếng Việt (2026-12-09)

- Nguồn:
  - blader/humanizer (MIT, tiếng Anh, chỉ lấy ý: câu đối "không phải X mà là Y", câu chốt
    rỗng, thổi phồng ý nghĩa, giọng quảng cáo, mở đầu câu lặp lại).
  - Bảng của ChatGPT và Gemini (mẫu regex + mức độ).
  - Lỗi thật đọc được trong lần đo 030849.
- Thêm `[[script.ai_tells]]` (regex, `max`, `fix`) và `max_same_opening = 3` vào `default` và
  `education`.
- Không chặn "không phải… mà là": mẫu mở đầu "phá hiểu lầm" cần nó (luật của humanizer:
  giữ câu đối khi nó sửa một hiểu lầm có thật). Có test bảo đảm ví dụ mở đầu của template
  không vướng luật chặn.
- Kết quả (lần đo 032819 so với 030849):

  | | Trước | Sau |
  |---|---|---|
  | Dấu hiệu giọng AI | 25 | 19 |
  | Câu mở đầu lặp vượt mức | 11 | 2 |
  | Đạt kiểm tra | 90% | 80% |
  | Số lần viết | 1,8 | 2,1 |
  | Thời gian | 23 s | 29 s |

  - Một bài trượt vì luật mới: bánh chưng có 5 câu mở đầu "Bánh chưng…".
  - Model 8B khó tự sửa lỗi lặp câu mở đầu khi chủ đề là một danh từ.
- Các cụm này vẫn lọt qua: "Bạn có bao giờ bị…" (mẫu chỉ bắt "tự hỏi/thắc mắc"), "điểm đến
  lý tưởng".
- Sai sự thật vẫn là lỗi lớn nhất:
  - Bạch Đằng: "gậy câu cá", "Đông Nam Á", "hơn 200 năm".
  - Lãi kép: bịa con số.
  - Luật về giọng văn không sửa được lỗi này → Q.4 / 4.5.
- 10 ý tưởng, mỗi ý đo 1 lần, nên chênh ±10% là trong mức nhiễu. Muốn chắc thì đo lại với
  `--repeat 2`.

### Đo lại `--repeat 2` (lần đo 034035, 20 kịch bản)

| | Mốc 030849 (10) | Q.2b 032819 (10) | Q.2b 034035 (20) |
|---|---|---|---|
| Đạt kiểm tra | 90% | 80% | 75% |
| Lệch độ dài | 12,4% | 14,1% | 11,6% |
| Số lần viết | 1,8 | 2,1 | 2,05 |
| Thời gian | 23 s | 29 s | 31 s |
| Dấu hiệu giọng AI mỗi bài, không tính dấu "?" | 1,4 | 0,4 | 0,7 |
| Câu mở đầu lặp vượt mức mỗi bài | 1,1 | 0,2 | 0,45 |

- Mẫu `ai_tells` **không làm bài nào trượt**: model sửa được khi viết lại.
- Lỗi khiến bài trượt ở lần đo 20 bài:
  - Luật mới: `same_opening` 3 bài.
  - Luật cũ: `banned_phrase` 2, `repeated_sentence` 2, `too_long` 1.
- → Luật câu mở đầu (`max_same_opening = 3`) là thứ làm tỉ lệ đạt giảm, và khiến AI viết lại
  nhiều nhất. Nó hay rơi vào bài lịch sử/khái niệm, nơi chủ đề là một danh từ (bầu trời,
  bánh chưng, Bạch Đằng).

### Nới `max_same_opening` 3 → 4 (lần đo 035429, `--repeat 2`, 20 kịch bản) — giữ mức này

| | Mốc 030849 | max = 3 (034035) | **max = 4 (035429)** |
|---|---|---|---|
| Đạt kiểm tra | 90% | 75% | **80%** |
| Lệch độ dài | 12,4% | 11,6% | **11,0%** |
| Số lần viết | 1,8 | 2,05 | 1,95 |
| Thời gian | 23 s | 31 s | 27,5 s |
| Dấu hiệu giọng AI mỗi bài, không tính "?" | 1,4 | 0,7 | **0,45** |
| Số câu thứ 4 trở đi mở đầu bằng cùng 2 từ, mỗi bài | 1,1 | 0,45 | 0,40 |

- Nới lên 4 không làm câu mở đầu lặp nhiều hơn (0,45 → 0,40). Tỉ lệ đạt và thời gian đều tốt
  hơn.
- Lỗi khiến bài trượt:
  - `banned_phrase` 3 (luật cũ).
  - `ai_tell` 2.
  - `same_opening` 1.
- Mốc chỉ đo 10 bài × 1 lần, nên 90% → 80% có một phần là do nhiễu.

## Q.3 — kịch bản mẫu (few-shot) (2026-12-09)

| Lần đo (`--repeat 2`, 20 bài) | Đạt | Lệch độ dài | Số lần viết | Thời gian | Giọng AI/bài | Mở đầu lặp/bài | Bài chép mẫu |
|---|---|---|---|---|---|---|---|
| không mẫu (035429) | 80% | 11,0% | 1,95 | 27,5 s | 0,45 | 0,40 | — |
| mẫu dán trong luật (041256) | 60% | 16,1% | 2,2 | 34,4 s | 0,80 | 0,60 | 3/20 |
| **mẫu là lượt hội thoại trước** (042538) | 70% | 15,0% | 1,75 | 25,1 s | **0,35** | **0,20** | **0/20** |

- **Đừng dán mẫu vào giữa luật** với model 8B:
  - Nó chép nguyên câu sang bài khác chủ đề (bài ngủ ngon có "giữ pin 20–80%", bài bầu trời có
    "dẫn nước biển vào ruộng").
  - Prompt dài hơn khiến nó bớt tuân luật.
- Đưa mẫu thành các lượt chat trước (user: ý tưởng → assistant: JSON) thì hết chép, giọng văn
  tốt nhất từ trước tới giờ. Nhưng tỉ lệ đạt và độ lệch độ dài kém hơn lúc chưa có mẫu một
  chút; với 20 bài, chênh lệch này có thể là nhiễu.
- **Kịch bản mẫu không sửa được sai sự thật**: Bạch Đằng "đặt mìn dưới sông"; mèo kêu rừ rừ
  được giải thích là "tiếng khóc, gặp nguy hiểm". Cần Q.4 (tự chấm) / 4.5 (nguồn sự thật) /
  model lớn hơn.
- Lời khuyên sửa lỗi kiểu "dùng 'nó' thay vì nhắc lại tên" bị model làm theo máy móc: 6 câu
  "Nó kêu rừ rừ…". Lời khuyên phải gợi ý **nhiều cách**, không đưa một từ thay thế.
- Mẫu hiện là bản nháp do Claude viết (`status = "draft"`). Theo roadmap, mẫu phải do chủ dự án
  viết hoặc duyệt.
