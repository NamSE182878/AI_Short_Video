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
