# Sự thật & chủ đề nhạy cảm

## Nguyên tắc của chủ dự án (2026-12-09)

- **Lịch sử là chủ đề nhạy cảm.** Chỉ viết khi chắc chắn và có thông tin uy tín, rõ ràng. Không
  chắc thì **không viết**. Viết sai sự thật có thể dẫn tới kiện tụng hoặc xử phạt.
- Muốn nâng chất lượng thì hỏi ChatGPT và Gemini ở side panel: hỏi đáp, tranh luận, nhờ chấm
  điểm.

## Hiện trạng (đo 2026-12-09, qwen3 8B chạy trên máy)

- Model **bịa ở mọi chủ đề**, không riêng lịch sử:
  - Bạch Đằng: "đặt mìn dưới sông", "gậy câu cá".
  - Phở: "đậu phộng rang", "bà đồng rắc thêm".
  - Bánh chưng: "rau thơm", "tượng trưng cho núi".
  - Mèo kêu rừ rừ: "tiếng khóc, gặp nguy hiểm".
  - Quán cà phê: tự đặt quãng đường, cảnh vật, cách pha.
- Luật về giọng văn (Q.2b) và kịch bản mẫu (Q.3) **không sửa được** lỗi này. Template còn có
  luật "thêm chi tiết thật (giờ giấc, dụng cụ, nguyên liệu)" để đủ độ dài: luật này **đẩy model
  bịa thêm**.
- ChatGPT và Gemini chấm 5 kịch bản của lần đo 042538 (thang 1–5, 6 tiêu chí):
  - ChatGPT trung bình ~2,5, Gemini ~2,0.
  - Hai bên cùng xếp bài lừa đảo cao nhất (3,3–3,8) và bài phở thấp nhất (1,0–1,7).
  - Cả hai đều cho rằng **bịa chi tiết là lỗi số 1**.

## Ý kiến ChatGPT + Gemini (cùng một câu hỏi, 2026-12-09)

- Hai bên đồng ý xếp hạng các phương án:
  1. **Bám nguồn** (B): chỉ viết từ nguồn người dùng đưa, kiểm lại từng câu.
  2. **Chặn chủ đề nhạy cảm khi không có nguồn** (A).
  3. Chỉ nói sự thật sách giáo khoa kèm nhãn cảnh báo (C). Gemini cho rằng không khả thi với
     8B, và nhãn cảnh báo không miễn trách nhiệm.
  4. Model tự kiểm (D): yếu. Nếu model biết là sai thì đã không viết.
- ChatGPT nhấn mạnh:
  - Kiểm tra theo **mệnh đề**, không chỉ theo tên/số. Ví dụ "Ngô Quyền đặt mìn ở Bạch Đằng" có
    tên và địa danh đúng nhưng hành động sai.
  - Nên có **kho sự thật đã được người duyệt** (fact registry: nguồn, ngày duyệt, phiên bản).
  - Chủ đề rủi ro cao phải qua **người duyệt** trước khi xuất video, và có **nhật ký kiểm tra**.
- Gemini nhấn mạnh:
  - Hậu kiểm bằng code: tên riêng, năm, con số trong kịch bản phải có trong nguồn.
  - Nhiệt độ thấp khi viết.
  - Phản biện: bắt người dùng tự tìm nguồn làm mất giá trị "1 chạm"; nguồn rác vẫn lọt qua;
    người dùng có thể lách bộ lọc từ khóa (vd. "trận thủy chiến năm 938").
- Dấu hiệu nhận ra chủ đề lịch sử/chính trị:
  - Tên triều đại, nhân vật, trận đánh, địa danh lịch sử.
  - Từ như khởi nghĩa, kháng chiến, chủ quyền, biển đảo, Đảng, Nhà nước.
  - Cụm "sự thật bị che giấu", "ai phản bội ai".
  - Năm có 3–4 chữ số.
- Dấu hiệu bịa cần soi kỹ: con số chính xác (quân số, thương vong), lời thoại trong ngoặc kép,
  động cơ/suy nghĩ của nhân vật, chi tiết chiến thuật, từ tuyệt đối ("duy nhất", "đầu tiên").
- Pháp lý:
  - Điều 8 Luật An ninh mạng 2018 cấm xuyên tạc lịch sử.
  - ChatGPT nói luật này đã được thay bằng Luật 116/2025/QH15 (hiệu lực 01/07/2026).
    **Chưa kiểm chứng.** Phải đọc văn bản chính thức trước khi trích dẫn; cần luật sư rà soát.

## S.1 — thử chống bịa bằng luật trong prompt (2026-12-09): KHÔNG đạt

Thay đổi: bỏ luật "thêm chi tiết thật" để đủ độ dài; thêm luật "chỉ nói điều chắc chắn, không tự
đặt tên/giá/nguyên liệu/con số"; thêm lỗi "so sánh nhất không có căn cứ"; nhiệt độ 0.3.

| Lần đo (20 kịch bản) | Đạt kiểm tra | Lệch độ dài | Ghi chú |
|---|---|---|---|
| 042538 (Q.3, trước) | 70% | 15,0% | |
| 123827 (S.1, nhiệt độ 0.3) | 55% | 11,3% | same_opening 1 → 5 bài |
| 124916 (S.1, nhiệt độ 0.7) | 55% | 13,9% | bịa còn nặng hơn |

- ChatGPT + Gemini chấm lại cùng 5 chủ đề: điểm "chính xác" **gần như không đổi** (Gemini
  2,6 → 2,6; ChatGPT tăng nhẹ ở 2 bài, giảm ở 1 bài). Model vẫn bịa: phở "dùng bún", "nước tương
  thay nước mắm"; bánh chưng "luộc nồi đất", "bánh chè tròn"; ngủ ngon tự đặt 37 °C, 20–22 °C.
- **Lịch sử tệ hơn mọi chủ đề**: cả hai nhiệt độ đều viết Bạch Đằng 938 do "Lý Thường Kiệt"
  chỉ huy (đúng: Ngô Quyền), có lần thành "quân Tống", "triều Lý". Bánh chưng có "người nông
  dân Triệu Tôn". → S.2 (chặn chủ đề nhạy cảm khi không có nguồn) là việc gấp.
- Model chép nguyên văn ví dụ trong thông báo lỗi ("Ban đêm…" → "Ban đêm, tiền bạn tiết kiệm…").
  Đã bỏ ví dụ cụ thể khỏi thông báo `same_opening`. Bài học: không đưa từ mẫu cụ thể vào
  thông báo sửa lỗi cho model 8B.
- Gemini chẩn đoán: ép đủ 5–10 cảnh mà không có dữ liệu đầu vào thì model 8B bịa để lấp chỗ.
  Luật chữ và nhiệt độ không chữa được thiếu kiến thức nền. Hướng sửa: bám nguồn (S.3), số cảnh
  theo lượng thông tin có thật, hoặc model lớn hơn (S.4).
- Giữ nhiệt độ 0.3 (ở 0.7 bịa tên người/triều đại nhiều hơn, lệch độ dài lớn hơn).

## S.2 — từ chối chủ đề nhạy cảm (2026-12-09): xong

- Dấu hiệu nằm trong `configs/safety/sensitive_topics.toml`: lịch sử, chính trị, tôn giáo +
  `max_history_year = 1990` ("năm 938", "thế kỷ XV", "257 TCN"). Đã tránh các từ hay chặn nhầm:
  "chế độ" (chế độ ăn), "nhà Lý/Trần/Minh" (nhà lý thuyết, nhà trần thấp), "năm 3" (sinh viên),
  "cách mạng" đứng một mình, "thế kỷ 21".
- Ý tưởng chạm chủ đề → từ chối, không gọi model. Kịch bản tự chèn → `sensitive_claim` bắt
  viết lại; hết 3 lần vẫn còn → dừng (`SensitiveTopicError`), không làm thành video.
- Eval 195754: Bạch Đằng bị từ chối ngay (2/2). **Bánh chưng bị dừng 2/2**: model 8B không
  viết nổi bài bánh chưng mà không nhắc "thời Hùng Vương" → chủ đề văn hóa gắn truyền thuyết
  cũng bị chặn. Chấp nhận (an toàn trước); S.3 (bám nguồn) sẽ mở lại các chủ đề này.
- Gỡ kịch bản mẫu Hai Bà Trưng (Claude tự viết, không có nguồn đối chiếu); thay bằng mẫu
  "hành tây cay mắt" (chủ dự án đã duyệt 2026-12-09).
- Bộ lọc từ khóa **có thể bị lách** (ChatGPT/Gemini đã cảnh báo, vd. "trận thủy chiến trên sông
  ở miền Bắc thế kỷ thứ mười"). Đây là lớp chặn đầu, không phải bảo đảm; lớp sau là S.3.

## S.3 — chế độ bám nguồn (2026-12-09): xong

- Người dùng dán đoạn nguồn (200–6000 ký tự). Có nguồn thì ý tưởng nhạy cảm được viết; prompt
  chỉ cho dùng NGUỒN, bỏ kịch bản mẫu, mở `num_ctx` 8192; code hậu kiểm: mọi con số và tên
  riêng (cụm chữ hoa) phải có trong nguồn (`unsourced_detail`), từ nhạy cảm phải có trong nguồn.
  Có nguồn thì "quá ngắn" chỉ là cảnh báo. Ý tưởng nhạy cảm mà hết lần viết vẫn còn chi tiết
  ngoài nguồn → dừng.
- Thử thật (qwen3 8B, nguồn tóm tắt SGK Lịch sử 6 về Bạch Đằng 938), 2 lần: **đúng hết tên
  người, năm, địa danh** (trước S.3: "Lý Thường Kiệt", "quân Tống").
- ChatGPT soi từng câu: bám nguồn 3/5 và 3,5/5. Lỗi còn lại máy chưa bắt:
  - sai nghĩa: "giúp dân tộc tự chủ suốt hơn một nghìn năm" (nguồn: *chấm dứt* hơn một nghìn
    năm Bắc thuộc) — cụm số chữ có trong nguồn nên hậu kiểm không thấy;
  - thêm thắt: "quân giặc vẫn chưa biết mình đã thua", "hiệu quả nhất thời đó";
  - sai thời: "rút lui khỏi Việt Nam" → đã bỏ "Việt Nam" khỏi `always_allowed`.
- Đề xuất của ChatGPT cho lớp tiếp theo (S.5): NLI/embedding so từng mệnh đề với câu nguồn;
  trích bộ ba chủ thể–hành động–đối tượng; luật cho cụm thời gian. Cần chọn model + giấy phép.
- Gemini lần này đăng xuất nên không hỏi được.

## Truyền thuyết, cổ tích (2026-12-09)

- Chủ dự án thử "truyện cổ tích thánh giống": app không chặn, model 8B bịa thành truyện "vị thần
  cho hạt giống quý" — sai hoàn toàn. Đã thêm nhóm `legend` vào `configs/safety/sensitive_topics.toml`
  (cần nguồn như lịch sử). Cố ý không có "thủy tinh" (cốc thủy tinh) và "gióng" đơn lẻ (gióng tre).

## S.5 — soát nghĩa từng câu (2026-12-09): xong

- Chủ dự án chọn dùng chính qwen3:8b làm người soát (không tải model NLI/embedding).
- Đo trên Bạch Đằng + nguồn SGK (45 giây, 3 lần mỗi lượt):
  1. Chỉ bắt model viết lại câu sai: **0/3** qua — mẫu "Kiến thức" ép cảnh "hiểu lầm", câu kết
     "ý nghĩa" và đúng 2 câu/cảnh, nguồn không có nên model bịa ("Lưu Hoằng Tháo bị thương").
  2. Thêm kế hoạch cảnh riêng khi có nguồn (`[source_mode]`), 1..N câu/cảnh: 1/3, nhưng bản
     được giữ chưa qua soát (lỗi code, đã sửa: soát mọi lần viết).
  3. Viết lại vẫn tệ dần (lặp câu, câu sai mới): **0/3**.
  4. Code cắt câu bị đánh dấu thay vì viết lại: **3/3**, nhưng soát cả bài một lượt bỏ sót
     "Lưu Hoằng Tháo tử trận, chấm dứt Bắc thuộc" (gán sai nguyên nhân).
  5. Soát theo nhóm 4 câu: **3/3**, không thấy câu sai sự thật; 90–140 giây/kịch bản.
- Bài học: với model 8B, **cắt câu sai an toàn hơn bắt viết lại**; soát ít câu một lượt chính
  xác hơn. Câu hỏi gợi mở không đưa đi soát. Lý do do model viết rất hay chép nguyên mô tả nhãn
  → bỏ nhãn "lời dẫn", không cho ví dụ lý do.
- Giá phải trả: người soát hơi khắt khe (đánh dấu cả câu tóm tắt đúng như "Thuyền giặc rút chạy,
  đâm vào cọc") → kịch bản ngắn (20–28 giây / 45), đôi chỗ hụt mạch. Lặp ý khác chữ không bị bắt.
- Vẫn là model tự soát bài của chính nó: lớp thêm, không thay người đọc lại trước khi đăng.
- Demo trên phòng thử nghiệm (Hai Bà Trưng + đoạn tóm tắt thử nghiệm, 40 giây): đúng hết tên, năm,
  địa danh; người soát cắt đúng câu bịa "Hai Bà Trưng hy sinh tại Cấm Khê" (nguồn chỉ nói rút về
  Cấm Khê) nhưng cắt nhầm "Năm 42, Mã Viện đem quân sang đàn áp". Kịch bản chỉ ~15 giây: model tự
  viết 1 câu/cảnh khi được phép 1..N. Lỗ hổng còn lại: câu hỏi mở đầu không được soát mà có thể
  ngầm khẳng định sai ("Hai Bà Trưng đánh bại quân Đông Hán thế nào?" — cuối cùng Hai Bà thua).

## Soát cả câu hỏi mở đầu (2026-12-09)

- Câu hỏi giờ cũng đưa đi soát; prompt dặn xét điều câu hỏi ngầm coi là đúng.
- Thử thật: "Hai Bà Trưng đánh bại quân Đông Hán thế nào?" bị đánh dấu; "Chiến thắng … có ý nghĩa
  gì?" qua; "Lưu Hoằng Tháo chết trận, sao quân Nam Hán lại thua?" bị đánh dấu (hơi khắt khe —
  nguồn có nói quân Nam Hán thua). Câu bị đánh dấu chỉ bị cắt nên an toàn, nhưng bài ngắn thêm.
- Chạy trọn Hai Bà Trưng + nguồn (40 giây): đúng hết, nhưng chỉ ~13 giây, 4 cảnh — độ dài là
  vấn đề lớn nhất còn lại của chế độ có nguồn.

## S.6 — độ dài vừa với nguồn (2026-12-09): xong

- Nguồn thử chỉ 110–140 từ → đủ cho ~23–29 giây; chọn 40–45 giây là không thể nếu không bịa.
  Giờ app hạ độ dài xuống mức nguồn đủ kể (số từ × 0,8 ÷ 3,8 từ/giây) và báo người dùng.
- Chỉ dặn "kể đủ mọi ý" trong prompt: 3/4 lần vẫn ~50% độ dài đã hạ (model bỏ ý). Thêm kiểm tra
  độ phủ bằng code (câu nguồn có < 30% cặp từ trong kịch bản = chưa kể) → trích nguyên ý còn thiếu
  cho model viết thêm: 4/4 lần đạt 88–112% độ dài đã hạ, đúng hết tên/năm/địa danh.
- Demo phòng thử nghiệm (Bạch Đằng, chọn 60 giây): hạ còn 29 giây, cảnh báo hiện rõ, kịch bản
  ~26 giây.
- Còn lại:
  - **sai thứ tự kể** ("Khởi nghĩa thắng lợi, Trưng Trắc làm vua" đặt sau trận Lãng Bạc) — người
    soát chỉ xét từng câu;
  - **lặp ý khác chữ** ("Lưu Hoằng Tháo tử trận" hai lần);
  - người soát không ổn định với câu ghép hai ý ("Lưu Hoằng Tháo tử trận, chiến thắng Bạch Đằng
    chấm dứt Bắc thuộc" lúc bị cắt, lúc qua);
  - cảnh báo "cần từ 6 đến 10 cảnh" hơi thừa khi bài ngắn theo nguồn.

## S.7 — kể đúng thứ tự như nguồn (2026-12-09): xong

- 18 kịch bản thật có nguồn: 3–4 bài đảo thứ tự (ví dụ "Trưng Trắc làm vua" sau "Năm 43, hy
  sinh"). Người soát S.5 xét từng câu nên không bắt được.
- Bắt model sắp lại: không ăn thua (còn nguyên sau 3 lần). Code chuyển câu về sau câu kể việc
  trước nó: đúng 4/4, giữ nguyên chữ nên không cần soát lại.
- Bẫy: câu chứa ý của hai câu nguồn ("Quân Nam Hán bị đắm, Lưu Hoằng Tháo tử trận") khớp ngang
  nhau → bị chuyển sai lên đầu. Sửa: hòa thì lấy câu nguồn được kể đủ hơn, vẫn hòa thì không
  chuyển ("thà để yên còn hơn đặt sai").
- Bẫy 2: bản có câu sai nguồn được giữ thay cho bản sau chỉ sai thứ tự (cùng 1 lỗi chặn) → cả
  job bị dừng. Sửa: lỗi sai sự thật xếp nặng hơn mọi lỗi khác.
- Còn lại: Bạch Đằng 1/4 lần dừng vì model viết "trận chiến" — từ này nằm trong danh sách chi
  tiết lịch sử của S.2 và không có trong nguồn. Là từ chung chung, có người soát S.5 rồi; cân
  nhắc: khi có nguồn, chỉ chặn tên riêng/năm/số không có trong nguồn, không chặn từ chung.
