# WORKTREE — luật chạy nhiều phiên song song

Mỗi phiên Claude (hoặc agent khác) làm một việc **trong một git worktree riêng, trên một nhánh
riêng**, để không sửa đè file của nhau.

## Luật

1. **Một việc = một nhánh = một worktree.** Tên nhánh: `<loại>/<mô-tả-ngắn>`
   (`feat/tts-vieneu`, `fix/subtitle-timing`, `docs/sync-guide`, `chore/ci`).
2. **Không hai phiên cùng sửa một khu vực.** Chia theo vùng file:

   | Vùng | Thư mục |
   |---|---|
   | core | `backend/src/shortvid/core/` |
   | providers | `backend/src/shortvid/providers/` |
   | devtools | `backend/src/shortvid/devtools/` |
   | api | `backend/src/shortvid/api/` |
   | ui | `frontend/` |
   | config | `configs/`, `registry/` |
   | docs | `docs/`, `*.md` ở gốc |

   Việc chạm vào `core` hoặc `registry/licenses.toml` (dùng chung nhiều nơi) làm **một mình**,
   merge xong rồi mới mở việc khác phụ thuộc vào nó.
3. **File chung hay xung đột** — `CHANGELOG.md`, `docs/ROADMAP.md`, `MAP.md`,
   `backend/uv.lock`: mỗi nhánh chỉ thêm dòng của mình; khi conflict thì giữ cả hai.
   `uv.lock` conflict → chạy lại `uv lock`, đừng sửa tay.
4. Mỗi nhánh phải xanh (ruff + pytest + license-check) trước khi merge vào `main`.
5. `main` luôn chạy được. Không push thẳng lên `main` khi có nhiều người — dùng Pull Request.
6. Worktree mới tự nhận `.env` nhờ `.worktreeinclude`; `.venv` thì tạo lại bằng
   `uv sync --extra dev` trong `backend/` của worktree đó.

## Lệnh

```powershell
git worktree add ..\AI_Short_Video-tts -b feat/tts-vieneu    # tạo
git worktree list                                             # xem
git worktree remove ..\AI_Short_Video-tts                     # xóa sau khi merge
```
