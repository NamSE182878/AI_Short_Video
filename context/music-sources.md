# Nguồn nhạc nền

## 2026-12-09 — quyết định cho bước 1.7

- Chủ dự án chọn **nhạc tự tạo bằng FFmpeg** (`music-synth-builtin`): ứng dụng tự sinh hợp âm
  từ công thức toán, không dùng bài hay mẫu thu âm của ai → dùng thương mại thoải mái, không bị
  YouTube Content ID nhận bản quyền. Nhược điểm: nhạc đơn giản, chỉ làm "nền".
- Mức nhạc: template `[music] volume_db` (mặc định -4 dB, giáo dục -6 dB) là mức trước ducking.
  Đo trên video thật: lời đọc ~-20 dBFS, nhạc lúc nghỉ ~-33 dBFS, lúc có lời nhỏ đi ~7 dB.
- Độ to tổng của video ~-20 LUFS; TikTok/YouTube thường nhắm ~-14 LUFS → có thể thêm chuẩn hóa
  độ to (loudnorm) sau nếu chủ dự án thấy video nhỏ tiếng.

## Nguồn chủ dự án tìm hiểu nhanh — để nghiên cứu sau (roadmap 1.13)

Chưa kiểm tra điều khoản tại nguồn chính thức; phải đọc kỹ và ghi vào `registry/licenses.toml`
(từng bài hoặc từng nguồn) trước khi dùng:

- **YouTube Audio Library** (trong YouTube Studio): nhiều bài cho phép kiếm tiền; một số bắt
  buộc ghi nguồn trong mô tả. Cần xem có được dùng ngoài YouTube (TikTok, Facebook) không.
- **TikTok Commercial Music Library (CML)**: đã cấp phép cho tài khoản doanh nghiệp/quảng cáo
  trên TikTok; tránh nhạc phổ thông của kho nhạc cá nhân khi bán hàng/quảng cáo.
- **Mixkit, Pixabay Music**: giấy phép thân thiện cho cả thương mại; lưu ý một số bài Pixabay
  có thể bị Content ID nhận.
- **Free Music Archive (FMA), Incompetech (Kevin MacLeod)**: Creative Commons — đọc từng bài
  (có cho thương mại không, có bắt buộc ghi tên không; CC-BY phải ghi credit).
- Nhạc AI: **ACE-Step** (Apache-2.0) chạy trong ComfyUI — nặng (vài GB, tốn VRAM 8GB), phải
  `/vet-repo` trước.

## 2026-12-09 — bước 1.13: thư viện nhạc của người dùng

- Làm: thư mục `data/music-library/` + phiếu `<bài>.license.toml` từng bài; nguồn nhạc chọn
  theo từng video (`--music-source library|synth`); nhãn video tính theo phiếu của đúng bài.
  Nhạc thư viện được chuẩn hóa ~-21 LUFS (đo: nhạc tự tạo ~-21 LUFS) để ducking như nhau.
  Hướng dẫn cho chủ dự án: `docs/guides/music-library.md`.
- Đọc điều khoản tại nguồn (tóm tắt, chưa phải tư vấn pháp lý):
  - **Pixabay** (license-summary + terms, cập nhật 2026-10-20): thương mại được, không bắt buộc
    ghi công ("by X via Pixabay" là tùy chọn); cấm bán/phân phối nguyên bài (standalone), cấm
    dùng gắn nhãn hiệu/logo gây hiểu lầm, cấm quảng bá chính trị. Terms: dùng để **quảng cáo
    sản phẩm** "có thể" cần thêm giấy phép, Pixabay không bảo đảm đã xin quyền → coi là
    `conditional`. Không nói về Content ID.
  - **YouTube Audio Library** (support.google.com/youtube/answer/3376882): được kiếm tiền trong
    YouTube Partner Program; bài CC phải ghi công trong mô tả; bài tải về không bị Content ID
    nhận. **Không** xác nhận dùng ngoài YouTube (TikTok, Facebook) → ngoài YouTube coi `unknown`.
  - **Free Music Archive** (License_Guide): đa số CC, FMA không cấp quyền thay nghệ sĩ. CC BY /
    BY-SA thương mại được (BY-SA: video cũng phải cùng giấy phép); BY-NC cấm thương mại; BY-ND
    cấm ghép vào video; mọi CC phải ghi công (tên bài, tác giả, nguồn, giấy phép + link).
  - **Mixkit**: trang mục lục giấy phép tải được nhưng chưa đọc được văn bản "Stock Music Free
    License". **Incompetech**: trang chỉ hiện khung (JavaScript) — chỉ thấy có giấy phép CC
    (bắt buộc ghi công) và giấy phép trả phí không cần ghi công. **TikTok CML**: link chuyển
    hướng tới trang mục lục blog, chưa đọc được điều khoản. → Ba nguồn này cần đọc lại sau.
- **Nhạc AI (ACE-Step)** chưa làm: cần `/vet-repo` + tải model nhiều GB → hỏi chủ dự án.
