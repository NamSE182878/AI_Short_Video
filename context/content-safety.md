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
