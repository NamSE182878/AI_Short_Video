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
- [x] 0.8 CI (GitHub Actions): lint + test + license-check chạy mỗi lần push — *xanh từ commit `3ea9d2f` (lint, unit, e2e với FFmpeg, license gate). Hai lần đầu đỏ vì một test thư viện nhạc cần FFmpeg mà CI chỉ cài FFmpeg sau bước unit*
- [x] 0.10 Quy trình SDLC (Agile lặp): `docs/PROCESS.md`, Definition of Done, tiêu chí nghiệm thu (SPEC §8), test 4 tầng, skill `/release`, mẫu PR/issue (ADR-0006)
- [x] 0.9 Cài Ollama + tải model LLM đầu tiên, kiểm tra chạy trên GPU — *Ollama 0.40.21, `qwen3:8b` 100% GPU, ~47 tok/s (nạp lần đầu ~54 s)*

## Phase 1 — MVP: ý tưởng → video (v0.1)

> Làm theo **lát cắt dọc** (ADR-0005): mỗi bước gồm provider, lệnh CLI, API và một tab trên
> **phòng thử nghiệm** (`uv run shortvid serve` → http://127.0.0.1:8000) để thử ngay.

- [x] 1.1 Provider LLM (Ollama) → sinh kịch bản JSON có schema (cảnh, lời thoại, mô tả hình) — *kèm `shortvid script`, `shortvid serve`, API `/api/script`, tab ① Kịch bản, lưu job vào `data/jobs/`*
- [x] 1.2 Kiểm tra & sửa JSON đầu ra của LLM (validate + retry); phát hiện chữ lạ ngoài ngôn ngữ đích (đã thấy `qwen3:8b` chèn từ tiếng Nga) → sinh lại câu đó; kịch bản hay **ngắn hơn** độ dài yêu cầu (45 s → ~24 s) → viết dài thêm — *`core/script_check.py`, AI tự viết lại tối đa 2 lần, giao diện hiện báo cáo kiểm tra*
- [x] 1.3 Provider TTS tiếng Việt (VieNeu-TTS) → file audio từng cảnh + thời lượng — *VieNeu v3 Turbo chạy CPU (ONNX), 25 giọng, `shortvid tts`, tab ② Giọng đọc, làm lại không tạo lại cảnh đã có. Kokoro (tiếng Anh) để sau: 4.4*
- [x] 1.4 Provider ASR (faster-whisper; FunASR tùy chọn) → căn thời gian phụ đề theo từng từ — *faster-whisper small chạy CPU (int8), chữ lấy từ kịch bản, Whisper chỉ cho thời gian; cách "ước lượng" không cần model; `shortvid subtitles`, tab ③ Phụ đề (karaoke, tải .srt). FunASR để sau*
- [x] 1.5 Provider hình ảnh qua ComfyUI API (workflow SDXL) → 1 ảnh/cảnh, khung 9:16 — *chủ dự án chọn FLUX.1 schnell fp8 (Apache-2.0) thay SDXL; ComfyUI v0.47.0 clone + venv riêng trong `tools/`, không custom node; ~14 s/ảnh 768×1344 trên RTX 4070 8GB; `shortvid images`, `shortvid comfyui`, tab ④ Ảnh (lưới ảnh, tạo lại từng cảnh); "ảnh tạm" khi ComfyUI chưa chạy*
- [x] 1.6 Composer (FFmpeg): ghép ảnh + Ken Burns zoom/pan + chuyển cảnh mượt + audio + phụ đề cháy chữ kiểu karaoke (tô sáng từng chữ theo thời gian Whisper của 1.4) + chỉnh màu nhẹ — *1080×1920 30 fps H.264/AAC; phụ đề ASS karaoke với font Be Vietnam Pro; video 32 s dựng ~14 s (bản xem nhanh 720p ~5 s); `shortvid video`, tab ⑤ Ghép video (danh sách bước còn thiếu, xem + tải .mp4)*
- [x] 1.7 Nhạc nền từ thư viện có giấy phép rõ ràng, tự giảm âm lượng khi có lời (ducking) — *chủ dự án chọn nhạc **tự tạo bằng FFmpeg** (không lấy bài của ai → 🟢, không lo Content ID): 4 tâm trạng (nhẹ nhàng, tươi sáng, sôi động, sâu lắng), ~1,3 s cho 1 phút nhạc; nhạc nhỏ đi ~7 dB khi có lời (sidechain); `shortvid music`, `shortvid video --music`, chọn/nghe thử ở tab ⑤. Thư viện nhạc thật: 1.13*
- [x] 1.8 Lệnh `shortvid make "ý tưởng"` chạy trọn pipeline, lưu từng bước vào thư mục job — *`shortvid make`, tiến độ từng bước/cảnh lưu ở `job.json` (`run`), cảnh báo khi phải dùng ảnh tạm/phụ đề ước lượng, lỗi thì dừng và giữ các bước đã xong; nút "⚡ Làm trọn video" ở tab ① chạy nền (một video một lúc). Máy dev: ý tưởng → video 1080×1920 15 s mất ~2,5 phút (ảnh FLUX chiếm ~60%)*
- [x] 1.9 Chạy lại từ bước bị lỗi (resume) thay vì chạy lại từ đầu — *`shortvid make --resume <job>`, nút "▶ Làm tiếp" (tab ①, cả từ lịch sử); bỏ qua bước đã xong và còn hợp lệ, giọng/ảnh dùng lại từng cảnh có sẵn, dùng lại tùy chọn lần trước; run bị dừng giữa chừng (tắt server) hiện "bị dừng" và làm tiếp được. Thử thật: tắt ComfyUI → lỗi ở bước ảnh → bật lại → làm tiếp chỉ mất ~94 s (ảnh + ghép)*
- [x] 1.10 Bộ test end-to-end với provider giả (mock) để chạy nhanh trong CI — *profile `ci` (kịch bản + giọng giả trong `providers/fakes.py`, phụ đề ước lượng, ảnh tạm, nhạc tự tạo, FFmpeg thật); `uv run pytest -m e2e` (3 test: CLI ra MP4 đúng chuẩn, làm tiếp sau lỗi, API) ~10 s; CI cài FFmpeg và chạy e2e — chạy lần đầu khi push (0.8)*
- [x] 1.11 Tính **nhãn quyền sử dụng** 🟢/🟡/🔴 cho mỗi video từ các thành phần đã dùng (SPEC §4); in ra ở CLI và ghi vào file `.json` đi kèm video — *`core/rights.py`; file `video/<chất lượng>.rights.json`; CLI `video`/`make`, API, tab ⑤ + "Làm trọn video" hiện nhãn và lý do. Video máy dev (Qwen3 + VieNeu + FLUX) = 🟢 có điều kiện (VieNeu); profile `ci` = 🔴*
- [x] 1.12 Ghim đúng `vieneu==3.8.7` trong `pyproject.toml` (hiện `>=3.8.7,<4`) và lưu bản chụp model card VieNeu v3 Turbo (ngày chụp + hash) vào `docs/legal/` làm bằng chứng điều khoản thương mại — *đã ghim; bản chụp revision `b5daee7` ở `docs/legal/model-cards/`. Lưu ý: SDK luôn tải từ nhánh main (không ghim được revision), nên chụp lại nếu tác giả cập nhật*
- [x] 1.13 Thư viện nhạc có giấy phép (tùy chọn, sau 1.7): thư mục nhạc của người dùng + phiếu giấy phép từng bài; nghiên cứu nguồn chủ dự án đã tìm (YouTube Audio Library, TikTok CML, Pixabay/Mixkit, FMA/Incompetech — xem `context/music-sources.md`); nhạc AI (ACE-Step, Apache-2.0, qua ComfyUI) phải `/vet-repo` trước — *`data/music-library/` + phiếu `<bài>.license.toml`; `--music-source library`; nhãn video theo phiếu của bài đã dùng; hướng dẫn `docs/guides/music-library.md`. Đã đọc điều khoản Pixabay, YouTube Audio Library, FMA; Mixkit/Incompetech/TikTok CML chưa đọc được đủ. ACE-Step chưa làm (cần `/vet-repo` + tải model)*

## Sự thật & chủ đề nhạy cảm (S) — chủ dự án duyệt 2026-12-09

> Làm **trước Q.4**. Nguyên tắc của chủ dự án: không chắc chắn và không có nguồn uy tín thì
> không viết; lịch sử là chủ đề nhạy cảm (xem `context/content-safety.md`). Đo bằng Q.1, và
> nhờ ChatGPT + Gemini chấm cùng bộ kịch bản trước/sau.

- [ ] S.1 Chống bịa ở mọi chủ đề: bỏ luật đẩy model thêm chi tiết; chỉ nói điều chắc chắn, không chắc thì nói chung; ngắn hơn còn hơn bịa; nhiệt độ viết thấp hơn
- [x] S.2 Nhận ra chủ đề nhạy cảm (lịch sử, chính trị, tôn giáo trước): không có nguồn thì không tự viết; giao diện nói rõ lý do và cách làm tiếp
- [x] S.3 Chế độ bám nguồn: ô "Nguồn tham khảo"; model chỉ viết từ nguồn; máy chặn câu có tên/năm/con số không có trong nguồn
- [x] S.5 Kiểm tra nghĩa từng câu so với nguồn: bắt câu đúng tên nhưng sai việc, sai quan hệ nhân quả ("tự chủ suốt hơn một nghìn năm") — chủ dự án chọn dùng qwen3:8b làm người soát (không tải thêm)
- [x] S.6 Độ dài vừa với nguồn: ước lượng số giây nguồn đủ kể, hạ độ dài + báo người dùng; bắt kể đủ mọi ý của nguồn
- [x] S.7 Kể đúng thứ tự như nguồn: code so thứ tự câu kể với thứ tự trong nguồn, câu đảo xa thì code chuyển về đúng chỗ
- [ ] S.4 *(Sau)* Kho sự thật do chủ dự án duyệt (có nguồn, ngày duyệt) cho chủ đề hay gặp; thử model lớn hơn (qwen3 14B) — cần tải về, hỏi trước

## Nâng chất lượng (Q) — chủ dự án duyệt 2026-12-08

> Chỉ dùng các thành phần đã có (không train, không giấy phép mới). Làm sau khi pipeline
> Phase 1 chạy trọn; mỗi mục vẫn là một vòng SDLC. Đo bằng Q.1 trước và sau mỗi thay đổi.

- [x] Q.1 Bộ đo chất lượng: ~10 ý tưởng mẫu cố định (mở rộng `configs/eval/ideas.toml`), chạy lại cả bộ sau mỗi thay đổi và so trước/sau — để biết thay đổi thật sự tốt hơn, không cảm tính — *`shortvid eval` (mức `script` nhanh / `full` làm trọn video), 10 ý tưởng, số đo tự động + phiếu chấm tay `scores.toml`, tự so với lần trước cùng mức, `--compare`/`--list`; lưu ở `data/eval/` (không lẫn Lịch sử). Hướng dẫn `docs/guides/quality-eval.md`*
- [x] Q.2 Kịch bản: template kỹ hơn cho từng thể loại (tông giọng, cấu trúc, điều cấm) — *kế hoạch cảnh theo tỉ lệ từng phần, ép số cảnh + 2 câu/cảnh bằng schema JSON, mẫu mở đầu/kết, cụm cấm (lỗi chặn), `key_facts`, cấm lặp câu, mô tả hình bỏ dấu. Đo 10 ý tưởng so với mốc Q.1: đạt kiểm tra 80% → 90%, độ dài lệch 16,3% → 12,4%, số lần AI viết 2,6 → 1,8, cảnh báo 1 → 0, thời gian như cũ (~23 s). Tham khảo ChatGPT + Gemini (`context/script-quality.md`). Còn sai sự thật ở chủ đề lịch sử → Q.4/4.5*
- [x] Q.3 Kịch bản: 3–5 kịch bản mẫu hay do chủ dự án viết cho mỗi thể loại, đưa vào prompt làm ví dụ (few-shot) — cách tăng chất lượng mạnh nhất — *`configs/examples/<template>/` (3 mẫu/thể loại, Claude viết, chủ dự án duyệt), gửi dưới dạng lượt hội thoại trước (dán vào luật thì model 8B chép câu). Đo: giọng AI 0,45 → 0,35/bài, mở đầu lặp 0,40 → 0,20, nhanh hơn; đạt kiểm tra 80% → 70%. Không sửa được sai sự thật*
- [ ] Q.4 Kịch bản: viết 2–3 bản, model tự chấm theo tiêu chí và chọn bản tốt nhất; giữ vòng tự kiểm tra/sửa của 1.2
- [ ] Q.5 Giọng đọc: chọn sẵn giọng VieNeu hợp nhất cho từng thể loại (trong 25 giọng)
- [ ] Q.6 Giọng đọc: chuẩn hóa văn bản tiếng Việt trước khi đọc — số, ngày tháng, chữ viết tắt (vd. "2026" → "hai nghìn không trăm hai mươi sáu")
- [ ] Q.7 Giọng đọc: khoảng nghỉ giữa các cảnh + chỉnh tốc độ đọc
- [ ] Q.8 Ảnh: bộ "phong cách" trong template (prompt, prompt loại trừ, seed cố định) để các cảnh đồng bộ — lưu ý FLUX schnell bỏ qua prompt loại trừ (xem 1.5)
- [ ] Q.9 Ảnh: tạo vài ảnh mỗi cảnh, chọn ảnh đẹp nhất, rồi phóng to (upscale) — model upscale phải qua license gate
- [x] Q.10 Nhạc tự nhỏ lại khi có lời đọc (ducking) — gắn với 1.7 — *xong cùng 1.7*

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
- [ ] 4.6 *(Tùy chọn, phương án dự phòng dài hạn)* Giọng riêng / giọng thương hiệu: thu 2–10 giờ, fine-tune từ model nền sạch. Chỉ làm khi điều khoản VieNeu thay đổi hoặc khi muốn giọng thương hiệu riêng (xem `context/voice-strategy.md`)
> 4.7–4.10 là **tính năng cho người dùng**: ai muốn thì tự tạo giọng của mình (một lựa chọn
> thêm trong app, không bắt buộc). Độc lập với 4.6; người dùng chỉ được tạo từ giọng của chính mình hoặc giọng có đồng ý.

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
- [ ] 5.8 *(Để sau, chỉ khi cần — hiện không bán dịch vụ)* Bản web: đăng nhập, hàng đợi GPU trên server

## Phase 6 — Phát hành & dùng kiếm tiền an toàn (v1.0)

> "Thương mại" = video làm ra được dùng quảng cáo/kiếm tiền; **không bán dự án** (chủ dự án
> làm rõ 2026-12-08). Mục nào chỉ cần khi bán phần mềm thì để ngoài phạm vi.

- [ ] 6.1 Rà soát pháp lý toàn bộ (luật sư) + điều khoản sử dụng + chính sách quyền riêng tư
- [ ] 6.2 *(Ngoài phạm vi — chỉ khi sau này muốn bán phần mềm)* License key / gói thuê bao
- [ ] 6.3 Gắn nhãn "nội dung do AI tạo" + metadata nguồn gốc (C2PA)
- [ ] 6.4 Đăng video tự động lên nền tảng (qua API chính thức)
- [ ] 6.5 Telemetry tùy chọn (opt-in), báo lỗi

---

## Nhật ký thay đổi roadmap

- 2026-12-09: Xong S.7 — câu kể sai thứ tự so với nguồn được code chuyển về đúng chỗ (model 8B không tự sắp lại được); bản có câu sai sự thật luôn xếp sau. 7 lần chạy thật sau cùng: 6 đúng thứ tự, 1 dừng vì từ "trận chiến" (luật S.2, chưa đổi).
- 2026-12-09: Xong S.6 — nguồn đủ cho bao nhiêu giây thì làm bấy nhiêu (hạ độ dài + cảnh báo `source_short` ở CLI/API/phòng thử nghiệm); kịch bản ngắn mà còn câu nguồn chưa kể → lỗi chặn `missing_ideas` trích nguyên các ý còn thiếu. Bạch Đằng 45 giây / Hai Bà Trưng 40 giây: từ 12–15 giây lên 21–33 giây (mục tiêu đã hạ 23–29), đúng hết tên/năm/địa danh.
- 2026-12-09: Xong S.5 — qwen3:8b soát từng nhóm 4 câu so với nguồn (đúng / thêm ngoài nguồn / trái nguồn, kèm bằng chứng); câu sai bị code cắt bỏ (còn ≥ 60% câu), cắt nhiều hơn thì viết lại; có nguồn thì dùng kế hoạch cảnh riêng không có "hiểu lầm"/"ý nghĩa". Bạch Đằng + nguồn: 0/3 → 3/3 qua, không còn câu sai sự thật; đổi lại kịch bản ngắn (20–28 giây thay vì 45) và chậm hơn (90–140 giây).
- 2026-12-09: Xong S.3 — ô "Nguồn tham khảo" / `--source-file` / trường `source`; có nguồn 200–6000 ký tự thì ý tưởng nhạy cảm được viết, prompt chỉ cho dùng nguồn, code hậu kiểm tên riêng + con số phải có trong nguồn (`core/grounding.py`). Thử thật Bạch Đằng + nguồn SGK: 2/2 đúng Ngô Quyền, Lưu Hoằng Tháo, 938/939, Cổ Loa; ChatGPT chấm bám nguồn 3–3,5/5 (lỗi còn lại ở mức nghĩa câu, máy chưa bắt).
- 2026-12-09: Xong S.2 — `configs/safety/sensitive_topics.toml` + `core/sensitive.py`; ý tưởng lịch sử/chính trị/tôn giáo bị từ chối trước khi gọi model (CLI mã 2, API 422), kịch bản tự chèn chi tiết lịch sử phải viết lại hoặc bị dừng. Eval: Bạch Đằng bị từ chối 2/2; bánh chưng bị dừng 2/2 vì model không bỏ được "thời Hùng Vương". Đạt 56,2% trên các ý tưởng còn lại, lệch độ dài 10%. Gỡ mẫu Hai Bà Trưng.
- 2026-12-09: Thử S.1 (luật chống bịa + nhiệt độ 0.3): **chưa đạt** — đạt kiểm tra 70% → 55%, độ chính xác (ChatGPT/Gemini chấm) gần như không đổi, Bạch Đằng vẫn sai người chỉ huy. Chưa tick; chờ chủ dự án chọn hướng (xem `context/content-safety.md`).
- 2026-12-09: Thêm phần **S (sự thật & chủ đề nhạy cảm)**, làm trước Q.4 — chủ dự án duyệt, sau khi ChatGPT/Gemini chấm 5 kịch bản ~2–2,5/5 và cùng chỉ ra lỗi số 1 là bịa chi tiết.
- 2026-12-09: Xong Q.3 (chủ dự án duyệt 6 mẫu). Q.1 bắt được bản đầu kém hơn (đạt 80% → 60%, model chép câu của mẫu); chuyển mẫu thành lượt hội thoại thì hết chép, giọng văn tốt hơn, nhưng đạt kiểm tra vẫn 70%. Ví dụ không sửa được sai sự thật ("đặt mìn dưới sông Bạch Đằng") → Q.4/4.5.
- 2026-12-09: Thêm Q.2b (kiểm tra "giọng AI" tiếng Việt, chủ dự án yêu cầu sau khi quét blader/humanizer). Đo `--repeat 2`: dấu hiệu giọng AI mỗi bài 1,4 → 0,45, câu mở đầu lặp 1,1 → 0,4, đạt kiểm tra 90% → 80% (luật chặt hơn; `max_same_opening` nới 3 → 4). Quét thêm Vincentwei1021/video-shotcraft: không dùng (chạy trên Remotion, giấy phép có điều kiện, khác kiểu video).
- 2026-12-09: Xong Q.2. Bộ đo Q.1 bắt được bản đầu **kém hơn** mốc (đạt 80% → 40%: model 8B chỉ viết 1 câu/cảnh khi số cảnh bị cố định); sửa bằng cách ép khuôn bằng schema JSON. Thử giới hạn số ký tự mỗi câu trong schema → model cắt chữ giữa từ, bỏ.
- 2026-12-09: Xong 0.8 (CI chạy xanh trên GitHub). GitHub báo các action `checkout@v4`, `setup-uv@v6` dùng Node.js 20 sắp bỏ — nâng phiên bản sau.
- 2026-12-09: Xong Q.1 (bộ đo chất lượng `shortvid eval`). 0.8 vẫn chờ chủ dự án push lên GitHub nên làm Q.1 trước.
- 2026-12-09: Xong 1.13 (thư viện nhạc có giấy phép). Nhạc AI ACE-Step để sau, cần chủ dự án duyệt `/vet-repo` + tải model.
- 2026-12-09: Xong 1.11 (nhãn quyền sử dụng từng video). Quyết định: điều kiện giấy phép của phần mềm chạy trên máy (GPL của FFmpeg/ComfyUI) không làm video thành "có điều kiện"; model giả có `test_only` → 🔴.
- 2026-12-09: Xong 1.10 (test end-to-end với model giả, profile `ci`). Đã thử trong môi trường giống CI (chỉ `dev` + `api`): 139 unit + 3 e2e đạt.
- 2026-12-09: Xong 1.9 (làm tiếp từ bước lỗi). Sửa thêm: video bị coi là cũ ngay khi audio từng cảnh đổi (trước chỉ xét `full.wav`).
- 2026-12-09: Xong 1.8 (`shortvid make` + nút "Làm trọn video"). Ý tưởng → video 15 s trong ~146 s trên máy dev.
- 2026-12-09: Xong 1.7 + Q.10 (nhạc tự tạo bằng FFmpeg + ducking) — chủ dự án chọn. Thêm 1.13 (thư viện nhạc có giấy phép, nghiên cứu nguồn sau).
- 2026-12-09: Xong 1.6 (ghép video bằng FFmpeg). Tải font Be Vietnam Pro (OFL). Cảnh khớp giọng đọc nhờ kéo dài mỗi cảnh thêm thời gian chuyển cảnh.
- 2026-12-08: Chủ dự án làm rõ: "thương mại" = video làm ra dùng kiếm tiền, **không bán dự án**; dự án **ưu tiên tiếng Việt**. 5.8 và 6.2 để ngoài phạm vi, Phase 6 đổi tên.
- 2026-12-08: Xong 1.12 (ghim `vieneu==3.8.7`, lưu model card). Ghi rõ 4.7–4.10 là tính năng tạo giọng tùy chọn cho người dùng.
- 2026-12-08: Thêm phần **Nâng chất lượng (Q.1–Q.10)** và mở rộng 1.6 (karaoke, chuyển cảnh, chỉnh màu) — chủ dự án duyệt. 4.6 thành tùy chọn; thêm 1.12 (ghim VieNeu 3.8.7 + lưu model card).
- 2026-12-08: Xong 1.5 (FLUX.1 schnell qua ComfyUI). Nạp model + ảnh đầu ~21 s, các ảnh sau ~14 s. FLUX bỏ qua prompt phủ định → logo vẫn có thể xuất hiện, dùng "Tạo lại".
- 2026-12-08: Xong 1.4 (faster-whisper small, CPU). Kịch bản 32 giây căn xong ~16 giây; tự chuyển sang ước lượng (làm lại cả bài) khi Whisper lỗi.
- 2026-12-08: Xong 1.3 (VieNeu v3 Turbo, CPU). Đo tốc độ đọc thật 3,84 từ/giây → chỉnh ước tính của 1.2 (3,0 → 3,8); sửa vòng tự sửa giữ bản gần mục tiêu nhất.
- 2026-12-08: Xong 1.2 (kiểm tra + tự sửa kịch bản). Áp dụng SDLC Agile lặp (0.10, ADR-0006, `docs/PROCESS.md`).
- 2026-12-08: Chuyển sang lát cắt dọc có phòng thử nghiệm (ADR-0005). Xong 1.1. Dữ liệu lưu ở `data/` (dev) hoặc thư mục ứng dụng (bản cài).
- 2026-12-08: Khởi tạo roadmap, hoàn thành Phase 0.1–0.6.
- 2026-12-08: Hoàn thành 0.7 (uv 0.13, Python 3.12.16, `uv.lock`, pytest + ruff sạch).
- 2026-12-08: Xong 0.9 (Ollama + qwen3:8b trên GPU). Thêm 5.0, 5.6–5.8: đóng gói cho người low-tech (SPEC §5).
- 2026-12-08: Harness 3 tầng (0.7c); viết CI (0.8, chờ push). Thêm 1.11, 3.6 (nhãn quyền sử dụng) và 4.6–4.10 (giọng riêng, tạo giọng 3 mức) — chủ dự án duyệt.
- 2026-12-08: Thêm 0.7b (vet-repo). Chọn stack: VieNeu + Kokoro, faster-whisper/FunASR, ComfyUI (ADR-0004).
