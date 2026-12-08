# Đồng bộ dự án giữa các máy

Repo: `https://github.com/NamSE182878/AI_Short_Video` (nên để **Private** — kiểm tra trong
Settings → General → Danger Zone → Change visibility).

## 3 câu

1. **Cất việc:** xong một bước thì commit và `git push` — mọi thứ quan trọng (code, docs, cấu
   hình, `context/`) nằm trong git; secrets nằm ở `.env` (không lên git).
2. **Lấy việc ở máy khác:** `git clone` lần đầu (hoặc `git pull` các lần sau), chép `.env` (mẫu: `env.example`)
   bằng kênh an toàn (trình quản lý mật khẩu, không gửi qua chat/email), rồi chạy
   `uv sync --extra dev` trong `backend/`.
3. **Model và video không đồng bộ qua git** (quá lớn): model tải lại theo profile, video
   nằm trong `outputs/` của từng máy.

## Lần đầu trên máy mới

```powershell
winget install --id astral-sh.uv -e
git clone https://github.com/NamSE182878/AI_Short_Video.git
cd AI_Short_Video\backend
uv sync --extra dev
uv run pytest
uv run shortvid doctor
```

## Trước mỗi lần push

```powershell
git status                      # không có .env, model, video
git diff --cached --stat
```

`.gitignore` đã chặn: `.env*`, `models/`, `outputs/`, `jobs/`, `cache/`,
`third_party/`, `.venv/`, `CLAUDE.local.md`, `.claude/settings.local.json`.
