# Quyết định sản phẩm đã chốt

_Cập nhật: 2026-12-08_

- **Tự động hóa hoàn toàn**: ý tưởng → video. Có FE + BE, đóng gói cho người khác tải về.
- **Local-first**, tier theo phần cứng (lite/standard/pro/cloud). Máy dev: tier standard.
- **Stack model** (ADR-0004, Accepted): VieNeu-TTS (vi) + Kokoro (en); faster-whisper
  (mặc định) / FunASR (tùy chọn); ComfyUI qua HTTP cho ảnh/video.
- **Nhãn quyền sử dụng video** 🟢 Thương mại / 🟡 Cá nhân / 🔴 Chỉ thử nghiệm phải hiển thị rõ
  trên giao diện (SPEC §4).
- **Tạo giọng 3 mức**: Nhanh / Tiêu chuẩn / Chuyên sâu, có xác minh chính chủ (SPEC §3,
  [voice-strategy.md](voice-strategy.md)).
- **Hiện tại** chủ dự án tự dùng/test/cải tiến → cài tay bằng dòng lệnh là được.
  **Tương lai** người dùng low-tech chỉ cần **tải 1 file cài hoặc mở web** (SPEC §5): bộ cài
  chứa sẵn mọi thứ, wizard lần đầu tự chọn gói và tải model, dịch vụ nền tự quản lý. Mọi
  quyết định kỹ thuật bây giờ không được chặn đường đóng gói này (vd. dịch vụ phụ phải gọi
  qua HTTP/localhost, cấu hình qua file, không phụ thuộc thao tác tay).
- **Làm theo lát cắt dọc** (ADR-0005): mỗi chức năng xong là thử được ngay trên phòng thử
  nghiệm web (`shortvid serve`), rồi mới làm chức năng tiếp. Thứ tự: kịch bản → giọng đọc →
  phụ đề → ảnh → ghép video.
- **Dữ liệu** lưu trên máy người dùng: `data/` khi dev, `%LOCALAPPDATA%\ShortVid` khi cài bản
  đóng gói; sau thêm SQLite (2.3); bản web dùng PostgreSQL + object storage.
- **Ảnh (2026-12-08, bước 1.5):** chủ dự án chọn **FLUX.1 schnell** (Apache-2.0, 🟢 thương mại
  hoàn toàn) thay vì SDXL (OpenRAIL++, có điều kiện), dù file lớn hơn (17 GB fp8) và chậm hơn
  trên 8 GB VRAM. ComfyUI cài bằng **clone repo + môi trường uv riêng** (không dùng bản
  portable) trong `tools/ComfyUI`, không custom node. Adapter SDXL vẫn có sẵn trong code.
- **Nâng chất lượng (2026-12-08):** chủ dự án duyệt danh sách cải tiến chỉ dùng thành phần đã
  có, không train — roadmap Q.1–Q.10 + 1.6 mở rộng. Ưu tiên: bộ đo chất lượng ~10 ý tưởng cố
  định (đo trước/sau mỗi thay đổi), kịch bản mẫu few-shot do chủ dự án viết (tác động lớn nhất),
  chuẩn hóa văn bản trước TTS, dựng video (Ken Burns, chuyển cảnh, karaoke, ducking, chỉnh màu)
  quyết định cảm giác chuyên nghiệp.
- **"Thương mại" nghĩa là gì (chủ dự án làm rõ 2026-12-08):** chủ dự án **không bán dự án/ứng
  dụng** cho bên nào. "Thương mại" = **video làm ra** được dùng để quảng cáo, bán hàng, đăng kênh
  bật kiếm tiền. Vì vậy license gate xét quyền dùng **đầu ra** (video, giọng, ảnh, nhạc) cho mục
  đích kiếm tiền; các việc kiểu bán phần mềm (thu phí, license key, SaaS, phân phối cho khách)
  không phải mục tiêu hiện tại.
- **Ưu tiên tiếng Việt cho người Việt (2026-12-08):** tiếng Việt là ngôn ngữ chính, ngôn ngữ khác
  chỉ là phụ. Mọi lựa chọn model, cài đặt, mặc định, giao diện, prompt, font, chuẩn hóa văn bản
  phải tối ưu cho tiếng Việt trước (dấu thanh, vùng miền Bắc/Trung/Nam, số/ngày kiểu Việt, nội
  dung hợp văn hóa Việt). Khi so sánh model, chấm bằng dữ liệu tiếng Việt.
- Harness Claude 3 tầng: MAP, SPEC, AGENTS, context/, rules, agents, worktree, plugin ghim commit.
