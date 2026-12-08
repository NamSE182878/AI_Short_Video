# Changelog

Định dạng theo [Keep a Changelog](https://keepachangelog.com/), phiên bản theo [SemVer](https://semver.org/).

## [Unreleased]

### Added
- Bước 1.2: `core/script_check.py` kiểm tra kịch bản (độ dài so với mục tiêu ±25%, chữ ngoài
  ngôn ngữ đích, số cảnh, độ dài câu); AI tự viết lại tối đa 2 lần và giữ bản tốt nhất; giao
  diện + CLI hiện báo cáo kiểm tra. Ngưỡng cấu hình trong template (`max_words_per_sentence`,
  `length_tolerance`).
- Quy trình SDLC Agile lặp: `docs/PROCESS.md`, ADR-0006, tiêu chí nghiệm thu SPEC §8, skill
  `/release`, `/next-step` đi đủ vòng (yêu cầu → … → demo), mẫu PR và issue trong `.github/`.
- Test tích hợp với model thật (`pytest -m integration`, tự bỏ qua khi thiếu model);
  bộ ý tưởng mẫu `configs/eval/ideas.toml`.
- Bước 1.1: provider Ollama (`qwen3-4b/8b/14b`) viết kịch bản JSON theo schema từ ý tưởng +
  mẫu nội dung; lệnh `shortvid script "ý tưởng"`.
- Phòng thử nghiệm web: `shortvid serve` (FastAPI, nhóm phụ thuộc `api`), tab ① Kịch bản,
  API `/api/health`, `/api/options`, `/api/script`, `/api/jobs`.
- Lưu job vào thư mục dữ liệu (`core/storage.py`): `data/jobs/<job_id>/job.json` +
  `script.json`; đổi chỗ bằng `SHORTVID_DATA_DIR`. ADR-0005.
- Mục `python-api-stack` trong sổ giấy phép; `.claude/launch.json` cho phòng thử nghiệm.
- Ollama 0.40.21 + model `qwen3:8b` trên máy dev (quét: `docs/legal/vetting/ollama__ollama.md`);
  chạy 100% GPU, ~47 token/giây.
- SPEC §5: trải nghiệm cài đặt cho người low-tech (1 bộ cài hoặc mở web, wizard lần đầu);
  roadmap 5.0, 5.6–5.8.
- Khung monorepo: `backend/`, `frontend/`, `configs/`, `registry/`, `docs/`.
- Roadmap, tài liệu kiến trúc, ADR 0001–0003, chính sách giấy phép.
- Core (stdlib): contracts, provider interfaces, provider registry, pipeline có resume.
- Sổ đăng ký giấy phép + lệnh `shortvid license-check` (chế độ dev/commercial).
- Phát hiện phần cứng + lệnh `shortvid doctor` gợi ý tier.
- Profiles `lite`, `standard`, `pro`; templates `default`, `education`.
- CLAUDE.md và skills: `next-step`, `add-provider`, `license-audit`, `new-adr`, `new-template`.
- Môi trường Python qua `uv`: ghim Python 3.12 (`backend/.python-version`), `uv.lock`,
  nhóm dev `pytest` + `ruff`; lệnh `uv run shortvid`.
- Lệnh `shortvid vet-repo` và skill `/vet-repo`: quét repo GitHub + model Hugging Face trước
  khi clone (giấy phép, mã đáng ngờ, binary/pickle, dependency qua OSV kể cả gói độc hại).
- Báo cáo quét trong `docs/legal/vetting/`: Kokoro, VieNeu-TTS, faster-whisper, FunASR, ComfyUI.
- 12 mục mới trong `registry/licenses.toml`; ADR-0004 (stack model ban đầu, Accepted).
- Harness Claude 3 tầng: `MAP.md`, `SPEC.md` (nhãn quyền sử dụng 🟢/🟡/🔴), `AGENTS.md`,
  `WORKTREE.md`, `context/`, `sources/`, `.claude/rules/`, agent `license-auditor`,
  `env.example`, `.worktreeinclude`, `docs/guides/sync-guide.md`.
- `.claude/settings.json`: luật chặn đọc secrets và lệnh git nguy hiểm; plugin dự án ghim
  commit đã quét — `example-skills`, 5 plugin `claude-for-legal`, `caveman` (bật),
  `gstack` (đăng ký, tắt).
- CI GitHub Actions (`ruff`, `pytest`, `license-check`).
- gstack bật: Bun 1.4.5, gstack 1.109.1.0 tại commit `494c06d` cài cấp máy, Core-10 skill
  `/gstack-*`, hook chặn lệnh phá hoại + skill contracts; plugin `gstack@gstack` bật.
- `vet-repo`: cảnh báo nằm trong comment được hạ xuống LOW; báo cáo cho 4 repo dev tool.
- Roadmap: 1.11, 3.6 (nhãn quyền sử dụng), 4.6–4.10 (giọng riêng, tạo giọng 3 mức).

### Changed
- `ScriptWriter` có thêm `revise_script(...)`; lỗi JSON từ model là `ScriptFormatError`.
- Ước tính tốc độ đọc tiếng Việt 3 từ/giây (trước là 2,5).
