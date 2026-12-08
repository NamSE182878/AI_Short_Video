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
- Harness Claude 3 tầng: MAP, SPEC, AGENTS, context/, rules, agents, worktree, plugin ghim commit.
