# MAP — bản đồ dự án

> Tìm gì ở đâu, lưu gì vào đâu. **Cập nhật file này mỗi khi tạo/di chuyển/xóa thư mục hoặc file
> quan trọng.** Claude đọc file này khi cần định vị.

## Gốc

| Đường dẫn | Chứa gì | Ai sửa |
|---|---|---|
| `CLAUDE.md` | Quy tắc cho Claude (bắt buộc), lệnh, skills | Team (commit) |
| `CLAUDE.local.md` | Sở thích cá nhân của người dùng máy này | Cá nhân (git-ignored) |
| `AGENTS.md` | Quy tắc chung cho mọi AI agent khác (Codex, Cursor…) → trỏ về CLAUDE.md | Team |
| `MAP.md` | File này | Team |
| `SPEC.md` | Sản phẩm phải đạt được gì (yêu cầu, quyền sử dụng video) | Chủ dự án |
| `WORKTREE.md` | Luật chạy nhiều phiên Claude song song | Team |
| `README.md` · `CHANGELOG.md` | Giới thiệu · nhật ký thay đổi | Team |
| `env.example` | Mẫu biến môi trường (không có giá trị thật). Chép thành `.env` — bị git-ignore và Claude không được đọc | Team |
| `.worktreeinclude` | File git-ignored được chép sang worktree mới (vd. `.env`) | Team |

## Thư mục

| Thư mục | Chứa gì | Lưu vào đây khi… |
|---|---|---|
| `backend/` | Engine Python: `src/shortvid/core` (stdlib), `providers/` (`llm_ollama`, `tts_vieneu`, `asr_whisper`, `asr_estimate`, `hf_cache`, `image_comfyui`, `image_placeholder`, `composer_ffmpeg`, `music_synth`, `music_library` = nhạc từ thư viện của người dùng, `fakes` = model giả cho profile `ci`), `services.py` (use case dùng chung CLI + API; nhãn quyền từng video ghi ở `data/jobs/<job>/video/<chất lượng>.rights.json`, tính trong `core/rights.py`; phiếu giấy phép nhạc: `core/music_library.py`; đo chất lượng `shortvid eval`: `core/evaluation.py`, kết quả ở `data/eval/<lần chạy>/`), `api/` (FastAPI + `static/` phòng thử nghiệm), `devtools/` (`vet_repo`, `comfyui` = bật ComfyUI), `cli.py`; `tests/` | Viết code backend |
| `frontend/` | Giao diện (Phase 3) | Viết code UI |
| `configs/profiles/` | Model nào cho từng bước, theo tier máy (`ci.toml` = chỉ để kiểm thử, model giả) | Đổi/thêm model |
| `configs/templates/` | Gói nội dung theo lĩnh vực (kèm ngưỡng kiểm tra kịch bản) | Thêm thể loại video |
| `assets/fonts/` | Font đóng gói kèm (Be Vietnam Pro + OFL.txt) — mỗi font có mục trong sổ giấy phép | Thêm font |
| `configs/workflows/` | Workflow ComfyUI dạng API (JSON, chỗ thay `{{prompt}}`, `{{seed}}`…) | Đổi cách sinh ảnh |
| `configs/safety/sensitive_topics.toml` | Từ/cụm nhận ra chủ đề nhạy cảm (lịch sử, chính trị, tôn giáo) + mốc năm; ý tưởng chạm vào bị từ chối (S.2) | Chặn nhầm/lọt chủ đề nhạy cảm |
| `configs/safety/grounding.toml` | Tên chung luôn được dùng khi viết bám nguồn (S.3) | Hậu kiểm bám nguồn chặn nhầm |
| `configs/examples/<template>/` | Kịch bản mẫu (few-shot) cho từng template, mỗi mẫu một file; `status` approved/draft (Q.3) | Thêm/duyệt kịch bản mẫu |
| `configs/eval/` | Bộ 10 ý tưởng mẫu cố định cho `shortvid eval` (đo chất lượng trước/sau mỗi thay đổi, Q.1) | Thêm ý tưởng đánh giá |
| `registry/licenses.toml` | Sổ giấy phép mọi thành phần sản phẩm | Thêm model/font/nhạc/runtime |
| `docs/ROADMAP.md` | Kế hoạch từng bước (= PLAN) | Xong/đổi một bước |
| `docs/PROCESS.md` | Quy trình SDLC: vòng lặp, Definition of Done, kế hoạch test, phát hành, vận hành | Đổi quy trình làm việc |
| `docs/ARCHITECTURE.md` · `docs/adr/` | Kiến trúc · quyết định kiến trúc | Quyết định lớn |
| `docs/legal/` | Chính sách giấy phép; `vetting/` báo cáo quét repo; `model-cards/` bản chụp model card làm bằng chứng điều khoản | Quét repo, rà pháp lý |
| `docs/guides/` | Hướng dẫn thao tác (đồng bộ máy, thư viện nhạc `music-library.md`, đo chất lượng `quality-eval.md`, …) | Viết hướng dẫn |
| `context/` | **Kiến thức lâu dài Claude học được**: quyết định, sở thích, phát hiện (vd. `script-quality.md` = chất lượng kịch bản). Mỗi chủ đề 1 file | Học được điều cần nhớ lâu dài |
| `sources/` | Tài liệu thô đầu vào (văn bản luật, kịch bản thu âm, tham khảo). File lớn/nhị phân bị git-ignore | Người dùng đưa tài liệu |
| `scripts/` | Script tiện ích của repo (không phải code sản phẩm) | Tự động hóa thao tác |
| `.claude/settings.json` | Plugin (ghim commit) + luật chặn quyền của dự án | Thêm/bỏ plugin đã quét |
| `.claude/launch.json` | Lệnh chạy phòng thử nghiệm (`shortvid serve`, cổng 8000) cho Browser pane | Thêm server dev |
| `.claude/skills/` | Skill riêng của dự án | Tạo quy trình tái sử dụng |
| `.claude/agents/` | Subagent chuyên trách | Tạo agent mới |
| `.claude/rules/` | Quy tắc theo đường dẫn (chỉ nạp khi làm việc ở đó) | Quy tắc riêng một khu vực |
| `.github/workflows/` | CI: lint + test + license-check | Đổi quy trình kiểm tra |
| `.github/pull_request_template.md` · `.github/ISSUE_TEMPLATE/` | Mẫu PR (checklist Definition of Done), mẫu báo lỗi/đề xuất | Đổi quy trình review/vận hành |

## Thư mục sinh ra lúc chạy (git-ignored, không commit)

`data/` (job, kịch bản, audio, video — ADR-0005; `data/music-library/` = nhạc + phiếu giấy phép của chủ dự án) · `backend/.venv/` · `models/` (model tải về, vd. `models/huggingface/` của VieNeu) · `jobs/` · `outputs/` (video tạo ra) · `cache/` · `third_party/` · `tools/` (runtime chủ dự án tự cài, vd. `tools/ComfyUI` + `.venv` riêng + model FLUX)
