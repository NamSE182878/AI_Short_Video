# Chính sách giấy phép (License Policy)

> Tài liệu này là quy trình nội bộ để **sàng lọc rủi ro**, không phải tư vấn pháp lý.
> Trước khi bán sản phẩm phải có luật sư rà soát (Roadmap 6.1).

## 1. Quy tắc bắt buộc

1. **Không có trong sổ = không được dùng.** Mọi model, trọng số (weights), runtime, thư viện
   phân phối kèm sản phẩm, font, nhạc, nguồn ảnh/video phải có mục trong
   `registry/licenses.toml` trước khi được thêm vào code hoặc profile.
2. **Giấy phép của code ≠ giấy phép của trọng số.** Kiểm tra cả hai. Ví dụ phổ biến:
   code MIT nhưng weights CC-BY-NC (cấm thương mại).
3. **Kiểm tra cả dữ liệu huấn luyện** khi giấy phép model có điều khoản kế thừa.
4. **Ghi nguồn chính thức** (`source`) và ngày kiểm tra. Đặt `verified = true` chỉ khi
   đã đọc toàn văn giấy phép tại nguồn.
5. **Chế độ thương mại** (`shortvid license-check --mode commercial`) phải sạch lỗi
   trước mỗi bản phát hành.

## 2. Giá trị `commercial`

| Giá trị | Ý nghĩa | Ở chế độ commercial |
|---|---|---|
| `yes` | Cho phép thương mại không điều kiện đáng kể | Cho qua |
| `conditional` | Cho phép nhưng có điều kiện (ngưỡng doanh thu, ghi công, hạn chế mục đích, nghĩa vụ GPL, bằng sáng chế...) | Cảnh báo nếu chưa `verified` |
| `no` | Cấm thương mại | **Chặn** |
| `unknown` | Chưa rõ | **Chặn** |

## 3. Các rủi ro đã biết cần theo dõi

- **FFmpeg**: bản build có x264/x265 là GPL; codec H.264/H.265 có vấn đề bằng sáng chế khi
  phân phối bộ mã hóa. Hướng xử lý: bản build LGPL + OpenH264 hoặc bộ mã hóa phần cứng
  (NVENC/AMF), gọi FFmpeg như tiến trình riêng.
- **TTS tiếng Việt chạy local**: nhiều model tốt (dựa trên XTTS, F5-TTS) có weights cấm
  thương mại. `edge-tts` dùng endpoint không chính thức → không dùng cho thương mại.
- **Sinh nhạc AI**: MusicGen weights CC-BY-NC → không dùng. Dùng thư viện nhạc có giấy phép
  từng bài.
- **Ảnh/video kho (Pexels, Pixabay...)**: được dùng thương mại nhưng có hạn chế
  (người/nhãn hiệu nhận diện được, không bán lại nguyên bản).
- **Thư viện GPL** (ví dụ PyQt): tránh trong bản phân phối đóng gói.

## 4. Nội dung đầu ra

- Gắn nhãn nội dung AI theo yêu cầu nền tảng (TikTok, YouTube, Meta) và luật nơi phát hành
  (ví dụ nghĩa vụ minh bạch của EU AI Act).
- Không nhân bản giọng nói / hình ảnh người thật khi không có sự đồng ý bằng văn bản.
- Dữ liệu cá nhân người dùng: tuân thủ Nghị định 13/2023/NĐ-CP và Luật Bảo vệ dữ liệu cá nhân
  của Việt Nam; GDPR nếu phục vụ người dùng EU.
- Điều khoản sử dụng phải nêu rõ người dùng chịu trách nhiệm về ý tưởng/nội dung họ nhập,
  và hệ thống có bộ lọc nội dung vi phạm.

## 5. Quy trình khi thêm thành phần mới

1. `/vet-repo` trước khi clone/cài bất kỳ repo, package từ git, hay custom node ComfyUI nào.
   Báo cáo lưu ở `docs/legal/vetting/`.
2. `/add-provider` để tích hợp model đã được duyệt.
3. `/license-audit` để rà soát định kỳ và trước mỗi bản phát hành.
