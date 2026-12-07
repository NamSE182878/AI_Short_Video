# Changelog

Định dạng theo [Keep a Changelog](https://keepachangelog.com/), phiên bản theo [SemVer](https://semver.org/).

## [Unreleased]

### Added
- Khung monorepo: `backend/`, `frontend/`, `configs/`, `registry/`, `docs/`.
- Roadmap, tài liệu kiến trúc, ADR 0001–0003, chính sách giấy phép.
- Core (stdlib): contracts, provider interfaces, provider registry, pipeline có resume.
- Sổ đăng ký giấy phép + lệnh `shortvid license-check` (chế độ dev/commercial).
- Phát hiện phần cứng + lệnh `shortvid doctor` gợi ý tier.
- Profiles `lite`, `standard`, `pro`; templates `default`, `education`.
- CLAUDE.md và skills: `next-step`, `add-provider`, `license-audit`, `new-adr`, `new-template`.
- Môi trường Python qua `uv`: ghim Python 3.12 (`backend/.python-version`), `uv.lock`,
  nhóm dev `pytest` + `ruff`; lệnh `uv run shortvid`.
