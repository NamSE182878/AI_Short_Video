# Roadmap — AI Short Video

> Mục tiêu cuối: **người dùng chỉ nhập ý tưởng → nhận video hoàn chỉnh đúng yêu cầu.**
>
> Nguyên tắc: mỗi bước nhỏ, chạy được, có test, được ghi lại. Đánh dấu `[x]` khi xong.
> Skill `/next-step` sẽ tự chọn mục chưa xong đầu tiên để làm.

Máy phát triển (2026-12-08): RTX 4070 Laptop 8GB VRAM · 32GB RAM · Ryzen AI 9 HX 370 → tier **standard**.

---

## Phase 0 — Nền móng (Foundation)

- [x] 0.1 Khung monorepo, tài liệu kiến trúc, ADR, roadmap
- [x] 0.2 Core contracts (data model) + provider interfaces (stdlib, không phụ thuộc ngoài)
- [x] 0.3 Sổ đăng ký giấy phép (`registry/licenses.toml`) + lệnh `license-check`
- [x] 0.4 Phát hiện phần cứng + gợi ý tier (`doctor`)
- [x] 0.5 Hồ sơ cấu hình theo tier (`configs/profiles/*.toml`) + gói nội dung mẫu
- [x] 0.6 CLAUDE.md + skills tự động hóa (`.claude/skills/`)
- [x] 0.7 Môi trường Python chuẩn: cài `uv`, ghim Python 3.12, lockfile, ruff, pytest
- [x] 0.7b Công cụ `vet-repo` + skill `/vet-repo`: quét mã độc & giấy phép trước khi clone
- [x] 0.7c Harness Claude 3 tầng: MAP, SPEC, AGENTS, WORKTREE, `context/`, `sources/`, rules, agent, plugin ghim commit, luật chặn secrets
- [ ] 0.8 CI (GitHub Actions): lint + test + license-check chạy mỗi lần push — *đã viết `.github/workflows/ci.yml`, chờ push để chạy lần đầu*
- [x] 0.10 Quy trình SDLC (Agile lặp): `docs/PROCESS.md`, Definition of Done, tiêu chí nghiệm thu (SPEC §8), test 4 tầng, skill `/release`, mẫu PR/issue (ADR-0006)
- [x] 0.9 Cài Ollama + tải model LLM đầu tiên, kiểm tra chạy trên GPU — *Ollama 0.40.21, `qwen3:8b` 100% GPU, ~47 tok/s (nạp lần đầu ~54 s)*

## Phase 1 — MVP: ý tưởng → video (v0.1)

> Làm theo **lát cắt dọc** (ADR-0005): mỗi bước gồm provider, lệnh CLI, API và một tab trên
> **phòng thử nghiệm** (`uv run shortvid serve` → http://127.0.0.1:8000) để thử ngay.

- [x] 1.1 Provider LLM (Ollama) → sinh kịch bản JSON có schema (cảnh, lời thoại, mô tả hình) — *kèm `shortvid script`, `shortvid serve`, API `/api/script`, tab ① Kịch bản, lưu job vào `data/jobs/`*
- [x] 1.2 Kiểm tra & sửa JSON đầu ra của LLM (validate + retry); phát hiện chữ lạ ngoài ngôn ngữ đích (đã thấy `qwen3:8b` chèn từ tiếng Nga) → sinh lại câu đó; kịch bản hay **ngắn hơn** độ dài yêu cầu (45 s → ~24 s) → viết dài thêm — *`core/script_check.py`, AI tự viết lại tối đa 2 lần, giao diện hiện báo cáo kiểm tra*
- [x] 1.3 Provider TTS tiếng Việt (VieNeu-TTS) → file audio từng cảnh + thời lượng — *VieNeu v3 Turbo chạy CPU (ONNX), 25 giọng, `shortvid tts`, tab ② Giọng đọc, làm lại không tạo lại cảnh đã có. Kokoro (tiếng Anh) để sau: 4.4*
- [x] 1.4 Provider ASR (faster-whisper; FunASR tùy chọn) → căn thời gian phụ đề theo từng từ — *faster-whisper small chạy CPU (int8), chữ lấy từ kịch bản, Whisper chỉ cho thời gian; cách "ước lượng" không cần model; `shortvid subtitles`, tab ③ Phụ đề (karaoke, tải .srt). FunASR để sau*
- [ ] 1.5 Provider hình ảnh qua ComfyUI API (workflow SDXL) → 1 ảnh/cảnh, khung 9:16
- [ ] 1.6 Composer (FFmpeg): ghép ảnh + Ken Burns zoom + audio + phụ đề cháy chữ
- [ ] 1.7 Nhạc nền từ thư viện có giấy phép rõ ràng, tự giảm âm lượng khi có lời (ducking)
- [ ] 1.8 Lệnh `shortvid make "ý tưởng"` chạy trọn pipeline, lưu từng bước vào thư mục job
- [ ] 1.9 Chạy lại từ bước bị lỗi (resume) thay vì chạy lại từ đầu
- [ ] 1.10 Bộ test end-to-end với provider giả (mock) để chạy nhanh trong CI
- [ ] 1.11 Tính **nhãn quyền sử dụng** 🟢/🟡/🔴 cho mỗi video từ các thành phần đã dùng (SPEC §4); in ra ở CLI và ghi vào file `.json` đi kèm video

## Phase 2 — Backend API (v0.2)

- [ ] 2.1 FastAPI: tạo job, xem tiến độ, tải kết quả
- [ ] 2.2 Hàng đợi job chạy nền (local: in-process; server: Redis) qua 1 interface
- [ ] 2.3 Lưu lịch sử job (SQLite, lớp repository để sau đổi sang PostgreSQL)
- [ ] 2.4 Tiến độ realtime (WebSocket/SSE)
- [ ] 2.5 Quản lý model: liệt kê, tải về, kiểm tra giấy phép trước khi tải

## Phase 3 — Giao diện người dùng (v0.3)

- [ ] 3.1 Khung frontend (React + TypeScript + Vite)
- [ ] 3.2 Màn hình: nhập ý tưởng → chọn mẫu → theo dõi tiến độ → xem/tải video
- [ ] 3.3 Chỉnh sửa trước khi render: sửa kịch bản, đổi ảnh từng cảnh, đổi giọng
- [ ] 3.4 Thư viện video đã tạo
- [ ] 3.5 Cài đặt: chọn tier/profile, chọn model, chế độ thương mại
- [ ] 3.6 Hiển thị nhãn quyền sử dụng trước khi render và trên từng video; bấm vào xem giải thích dễ hiểu (khi nào được thương mại, khi nào chỉ đăng MXH cá nhân, khi nào chỉ thử nghiệm) và cách nâng nhãn

## Phase 4 — Đa dụng (v0.4)

- [ ] 4.1 Hệ gói nội dung (template pack): nhiều lĩnh vực, người dùng tự tạo
- [ ] 4.2 Tự chọn profile theo phần cứng lúc khởi động lần đầu
- [ ] 4.3 Sinh video AI (clip ngắn) cho tier pro
- [ ] 4.4 Đa ngôn ngữ (giao diện + nội dung)
- [ ] 4.5 Đánh giá chất lượng tự động (LLM chấm kịch bản, kiểm tra độ dài, độ khớp phụ đề)
- [ ] 4.6 Giọng riêng của chủ dự án: kịch bản thu âm tiếng Việt, thu 2–10 giờ, fine-tune từ model nền sạch → giọng mặc định thương mại (xem `context/voice-strategy.md`)
- [ ] 4.7 Interface `VoiceCloner` + hồ sơ giọng (mức, model nền, bằng chứng đồng ý, giấy phép)
- [ ] 4.8 Tạo giọng mức **Nhanh** (zero-shot, vài giây mẫu, thu trực tiếp trong app + câu xác minh ngẫu nhiên)
- [ ] 4.9 Tạo giọng mức **Tiêu chuẩn** (LoRA, 10–30 phút mẫu) và **Chuyên sâu** (2–10 giờ, tier pro/cloud)
- [ ] 4.10 Watermark âm thanh + quản lý/xóa giọng của người dùng

## Phase 5 — Đóng gói & Cloud (v0.5)

> Mục tiêu Phase 5 (SPEC §5): người dùng low-tech **chỉ tải 1 file cài hoặc mở web** —
> không terminal, không cài Python/Git/Ollama bằng tay.

- [ ] 5.0 ADR: cách phân phối các dịch vụ phụ (Ollama/llama.cpp, ComfyUI GPL, FFmpeg LGPL) trong bộ cài — gồm cả bản FFmpeg trong wheel PyAV (có x264/x265 GPL, xem registry `pyav-ffmpeg`)
- [ ] 5.1 Bộ cài desktop (Tauri) kèm backend Python đóng gói sẵn
- [ ] 5.2 Model tải theo yêu cầu từ nguồn chính thức (không nhúng vào bộ cài)
- [ ] 5.3 Provider cloud (LLM, TTS, ảnh, video) dùng API key của người dùng
- [ ] 5.4 Docker image cho chế độ server
- [ ] 5.5 Tự động cập nhật ứng dụng
- [ ] 5.6 Trình hướng dẫn lần đầu: đo máy → chọn gói chất lượng → tải model có thanh tiến độ/tiếp tục được
- [ ] 5.7 App tự quản lý dịch vụ nền (bật/tắt/kiểm tra sức khỏe), lỗi hiển thị bằng tiếng người + nút "Sửa giúp tôi"
- [ ] 5.8 Bản web (SaaS): đăng nhập, hàng đợi GPU trên server, tính phí theo gói

## Phase 6 — Thương mại hóa (v1.0)

- [ ] 6.1 Rà soát pháp lý toàn bộ (luật sư) + điều khoản sử dụng + chính sách quyền riêng tư
- [ ] 6.2 License key / gói thuê bao
- [ ] 6.3 Gắn nhãn "nội dung do AI tạo" + metadata nguồn gốc (C2PA)
- [ ] 6.4 Đăng video tự động lên nền tảng (qua API chính thức)
- [ ] 6.5 Telemetry tùy chọn (opt-in), báo lỗi

---

## Nhật ký thay đổi roadmap

- 2026-12-08: Xong 1.4 (faster-whisper small, CPU). Kịch bản 32 giây căn xong ~16 giây; tự chuyển sang ước lượng (làm lại cả bài) khi Whisper lỗi.
- 2026-12-08: Xong 1.3 (VieNeu v3 Turbo, CPU). Đo tốc độ đọc thật 3,84 từ/giây → chỉnh ước tính của 1.2 (3,0 → 3,8); sửa vòng tự sửa giữ bản gần mục tiêu nhất.
- 2026-12-08: Xong 1.2 (kiểm tra + tự sửa kịch bản). Áp dụng SDLC Agile lặp (0.10, ADR-0006, `docs/PROCESS.md`).
- 2026-12-08: Chuyển sang lát cắt dọc có phòng thử nghiệm (ADR-0005). Xong 1.1. Dữ liệu lưu ở `data/` (dev) hoặc thư mục ứng dụng (bản cài).
- 2026-12-08: Khởi tạo roadmap, hoàn thành Phase 0.1–0.6.
- 2026-12-08: Hoàn thành 0.7 (uv 0.13, Python 3.12.16, `uv.lock`, pytest + ruff sạch).
- 2026-12-08: Xong 0.9 (Ollama + qwen3:8b trên GPU). Thêm 5.0, 5.6–5.8: đóng gói cho người low-tech (SPEC §5).
- 2026-12-08: Harness 3 tầng (0.7c); viết CI (0.8, chờ push). Thêm 1.11, 3.6 (nhãn quyền sử dụng) và 4.6–4.10 (giọng riêng, tạo giọng 3 mức) — chủ dự án duyệt.
- 2026-12-08: Thêm 0.7b (vet-repo). Chọn stack: VieNeu + Kokoro, faster-whisper/FunASR, ComfyUI (ADR-0004).
