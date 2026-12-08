# ADR-0005: Làm theo "lát cắt dọc" có trang thử nghiệm, và nơi lưu dữ liệu

- Trạng thái: Accepted (chủ dự án duyệt 2026-12-08)
- Ngày: 2026-12-08

## Bối cảnh

Roadmap cũ làm hết pipeline dòng lệnh (Phase 1), rồi mới làm API (Phase 2) và giao diện
(Phase 3). Chủ dự án muốn **mỗi bước nhỏ đều thử được ngay trên giao diện** rồi mới làm tiếp.
Chủ dự án cũng hỏi dữ liệu sẽ được lưu ở đâu.

## Quyết định

1. **Lát cắt dọc.** Mỗi chức năng (kịch bản, giọng đọc, phụ đề, ảnh, ghép video) được làm
   trọn một lượt gồm: provider, use case trong `shortvid/services.py`, lệnh CLI, endpoint
   `/api/...` và một tab trên **phòng thử nghiệm**. Phòng thử nghiệm là một trang HTML tĩnh
   do backend phục vụ (`backend/src/shortvid/api/static/`), không cần Node hay bước build.
   Giao diện React (Phase 3) sẽ thay trang này sau, dùng lại cùng API.
2. **API:** FastAPI + uvicorn, nằm trong nhóm phụ thuộc tùy chọn `api`, nên core vẫn chỉ dùng
   stdlib. Server chỉ nghe trên `127.0.0.1`.
3. **Nơi lưu dữ liệu.** Mỗi job là một thư mục `jobs/<job_id>/` chứa `job.json` (yêu cầu,
   trạng thái, thời gian) và các file kết quả (`script.json`, sau này thêm audio, ảnh, phụ đề,
   video). Thư mục dữ liệu được chọn theo thứ tự:
   1. biến môi trường `SHORTVID_DATA_DIR`;
   2. `<thư mục dự án>/data/` khi chạy từ mã nguồn (git-ignored);
   3. thư mục ứng dụng của người dùng khi chạy bản đóng gói: `%LOCALAPPDATA%\ShortVid` trên
      Windows, `~/Library/Application Support/ShortVid` trên macOS,
      `~/.local/share/shortvid` trên Linux.

   Model (nhiều GB) để riêng, không nằm trong thư mục job.
4. **Về sau:** thêm SQLite làm mục lục và lịch sử (roadmap 2.3) qua lớp repository; file lớn
   vẫn để trên đĩa. Bản web SaaS (5.8) dùng PostgreSQL và object storage tương thích S3 qua
   cùng interface đó.

## Hệ quả

- Mỗi bước trong Phase 1 bây giờ có thêm phần API và tab giao diện. Phase 2 và 3 chỉ còn làm
  hàng đợi, lưu trữ bằng DB và giao diện React hoàn chỉnh.
- Dữ liệu người dùng ở lại trên máy họ (local-first, tốt cho quyền riêng tư). Bộ cài sau này
  chỉ cần không đặt `SHORTVID_DATA_DIR`.
