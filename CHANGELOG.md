# Changelog

Định dạng theo [Keep a Changelog](https://keepachangelog.com/), phiên bản theo [SemVer](https://semver.org/).

## [Unreleased]

### Added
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
