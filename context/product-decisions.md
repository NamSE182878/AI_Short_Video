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
- Harness Claude 3 tầng: MAP, SPEC, AGENTS, context/, rules, agents, worktree, plugin ghim commit.
