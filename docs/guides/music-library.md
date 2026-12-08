# Thư viện nhạc của bạn (bước 1.13)

Ngoài nhạc do ứng dụng tự tạo (luôn 🟢), bạn có thể dùng **bài nhạc của mình**: tải từ nguồn
có giấy phép, chép vào thư mục nhạc, và điền **phiếu giấy phép** cho từng bài. Ứng dụng chỉ
dùng bài có phiếu hợp lệ, và nhãn quyền sử dụng của video tính theo đúng phiếu của bài đã dùng.

> Nhãn là công cụ hỗ trợ, không phải tư vấn pháp lý. Bạn tự chịu trách nhiệm điền phiếu đúng.

## 1. Chép nhạc vào thư mục

- Máy dev: `data/music-library/` (trong thư mục dự án). Muốn dùng thư mục khác: đặt biến môi
  trường `SHORTVID_MUSIC_LIBRARY`.
- Định dạng: `.mp3`, `.wav`, `.m4a`, `.ogg`, `.flac`. Bài ngắn hơn video sẽ được lặp lại.

## 2. Điền phiếu giấy phép

```powershell
cd backend; uv run shortvid music --library-template ten-bai.mp3
```

Lệnh tạo file `ten-bai.license.toml` cạnh bài nhạc. Mở bằng Notepad, điền:

| Trường | Ý nghĩa |
|---|---|
| `title`, `artist` | Tên bài, tác giả |
| `source_url` | Trang bạn tải bài (bằng chứng nguồn gốc) — **bắt buộc** |
| `license` | Tên giấy phép, vd. `Pixabay Content License`, `CC BY 4.0` — **bắt buộc** |
| `commercial` | `yes` / `conditional` / `no` / `unknown` — được dùng cho video kiếm tiền không? |
| `credit` | Câu ghi công phải dán vào mô tả video (để trống nếu không bắt buộc) |
| `moods` | Tâm trạng: `calm`, `uplifting`, `energetic`, `emotional` |
| `checked_on` | Ngày bạn đọc giấy phép tại `source_url`, vd. `2026-12-09` |
| `content_id` | `true` nếu biết bài có đăng ký Content ID (có thể bị nhận bản quyền) |

Nhãn của video theo phiếu: `yes` → 🟢 · `conditional` → 🟢 có điều kiện · `no` → 🟡 (không
được kiếm tiền) · `unknown` → 🔴 (không đăng công khai).

Kiểm tra thư viện:

```powershell
cd backend; uv run shortvid music --library
```

## 3. Dùng cho video

- Phòng thử nghiệm, tab ⑤: **Nguồn nhạc → Thư viện nhạc của tôi**, chọn tâm trạng, bấm
  🎵 Nghe thử; 🔀 Đổi bài khác nếu muốn bài khác cùng tâm trạng.
- Dòng lệnh: `uv run shortvid video --job <job> --music-source library --music calm`
  hoặc `uv run shortvid make "ý tưởng" --music-source library`.
- Nếu bài cần ghi công, câu ghi công hiện trong "Cần ghi công" dưới video và trong file
  `video/final.rights.json` — nhớ dán vào mô tả khi đăng.

## 4. Gợi ý nguồn nhạc (tóm tắt ngày 2026-12-09 — luôn đọc lại điều khoản trước khi dùng)

- **Pixabay Music**: được dùng cả thương mại, không bắt buộc ghi công; cấm bán lại nguyên bài.
  Điều khoản có câu: dùng để **quảng cáo/bán sản phẩm** có thể cần thêm giấy phép → điền
  `commercial = "conditional"` và ghi chú.
- **YouTube Audio Library** (trong YouTube Studio): được bật kiếm tiền **trên YouTube**; bài
  Creative Commons phải ghi công. Trang trợ giúp **không nói** được dùng trên TikTok/Facebook →
  nếu đăng ngoài YouTube, coi như chưa rõ (`unknown`).
- **Free Music Archive (Creative Commons)**: CC BY / BY-SA → được thương mại, phải ghi công
  (tên bài, tác giả, nguồn, giấy phép); BY-NC → `no`; BY-ND → không được ghép vào video.
- **Mixkit, Incompetech, TikTok Commercial Music Library**: chưa đọc được đủ điều khoản —
  đọc trang giấy phép của từng bài trước khi điền phiếu.
