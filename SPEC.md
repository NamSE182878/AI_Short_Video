# SPEC — Sản phẩm phải đạt được gì

> Kế hoạch *làm thế nào* nằm ở [docs/ROADMAP.md](docs/ROADMAP.md). File này nói *cái gì* và *vì sao*.

## 1. Mục tiêu

Người dùng nhập **một ý tưởng** → nhận **video ngắn hoàn chỉnh** (kịch bản, giọng đọc, hình/clip,
phụ đề, nhạc) đúng yêu cầu, có thể chỉnh trước khi xuất.

## 2. Người dùng

- Người làm nội dung cá nhân (TikTok/Shorts/Reels), không biết kỹ thuật.
- Doanh nghiệp nhỏ làm video quảng bá.
- Chạy trên máy của chính họ (desktop), máy yếu hay mạnh đều dùng được.

## 3. Yêu cầu chức năng

1. Nhập ý tưởng, chọn mẫu nội dung (lĩnh vực), ngôn ngữ, độ dài.
2. Pipeline tự động: kịch bản → giọng → hình → phụ đề → nhạc → ghép.
3. Xem và sửa từng cảnh trước khi render.
4. Đổi model/tier theo máy; tùy chọn dịch vụ cloud bằng API key riêng.
5. Tạo giọng riêng 3 mức: Nhanh (vài giây mẫu), Tiêu chuẩn (10–30 phút), Chuyên sâu (vài giờ),
   có xác minh chính chủ.
6. Thư viện video đã tạo; xuất MP4 9:16.

## 4. Quyền sử dụng video — BẮT BUỘC hiển thị trên giao diện

Mỗi video được gắn **nhãn quyền sử dụng**, tính tự động từ giấy phép của **mọi thành phần**
đã dùng để tạo nó (model, giọng, font, nhạc, ảnh) theo `registry/licenses.toml`. Nhãn thấp nhất
trong các thành phần quyết định nhãn của video.

| Nhãn | Khi nào | Người dùng được phép |
|---|---|---|
| 🟢 **Thương mại** | Mọi thành phần `commercial = yes`, hoặc `conditional` đã xác minh và đáp ứng điều kiện | Kiếm tiền, quảng cáo, bán hàng, làm cho khách hàng, kênh bật kiếm tiền |
| 🟡 **Cá nhân / phi thương mại** | Có thành phần chỉ cho phép phi thương mại | Đăng mạng xã hội để giải trí, chia sẻ cá nhân. **Không** bật kiếm tiền, không quảng cáo/bán hàng, không làm cho khách |
| 🔴 **Chỉ thử nghiệm** | Có thành phần `unknown`, hoặc giấy phép cấm phân phối | Xem riêng trên máy. **Không** đăng công khai |

Yêu cầu giao diện:

- Nhãn hiển thị **trước khi render** (khi chọn model/giọng) và **trên mỗi video** trong thư viện.
- Bấm vào nhãn → giải thích bằng lời dễ hiểu: thành phần nào gây giới hạn, vì sao, cách nâng nhãn
  (vd. "đổi sang giọng X để được thương mại").
- Cảnh báo rõ: kênh **có bật kiếm tiền** (YouTube Partner, TikTok Creator Rewards…) hoặc
  **gắn sản phẩm/affiliate** = **thương mại**, kể cả khi là kênh cá nhân.
- Ghi nhãn + danh sách thành phần + giấy phép vào metadata file xuất (và file `.json` đi kèm) để
  chứng minh nguồn gốc khi cần.
- Mọi video luôn kèm gợi ý gắn nhãn "nội dung do AI tạo" theo quy định của nền tảng.
- Nhãn là **công cụ hỗ trợ, không phải tư vấn pháp lý** — ghi rõ trong ứng dụng.

## 5. Trải nghiệm cài đặt — cho người dùng ít rành công nghệ

> Giai đoạn hiện tại: chủ dự án tự dùng, test, cải tiến (cài tay bằng dòng lệnh là chấp nhận
> được). **Sản phẩm phát hành** thì người dùng **không bao giờ phải mở terminal**.

Hai cách dùng, cùng một backend:

| Cách | Người dùng làm gì | Ghi chú |
|---|---|---|
| **Ứng dụng desktop** | Tải 1 file cài → bấm Next → mở app | Chạy trên máy họ, miễn phí chi phí GPU cho mình |
| **Web** | Mở trang web → đăng nhập → dùng | Chạy trên server GPU của mình; tính phí theo gói |

Yêu cầu cho bản desktop:

1. **Một bộ cài duy nhất** chứa sẵn: giao diện, backend Python (đã đóng gói, không cần cài
   Python), FFmpeg. Không yêu cầu cài uv, Git, Bun, Node.
2. **Trình hướng dẫn lần đầu (first-run wizard):** tự đo cấu hình máy → đề xuất gói chất lượng
   phù hợp bằng lời dễ hiểu ("Máy bạn hợp với gói Tiêu chuẩn") → tải model với thanh tiến độ,
   tạm dừng/tiếp tục được, báo dung lượng ổ cứng cần dùng.
3. **Dịch vụ phụ** (LLM runtime, ComfyUI…) được app **tự khởi động/tắt** ở nền, chỉ nghe trên
   `localhost`; người dùng không thấy chúng.
4. **Lỗi hiển thị bằng tiếng người**, kèm nút "Sửa giúp tôi" (chạy chẩn đoán như `doctor`).
5. Tự cập nhật app; model mới được đề xuất, không tự tải khi chưa hỏi.
6. Máy quá yếu → gợi ý dùng bản web thay vì để app chạy chậm.

## 6. Yêu cầu phi chức năng

- Chạy local-first; không gửi dữ liệu người dùng ra ngoài trừ khi họ bật dịch vụ cloud.
- Mọi thành phần bên thứ ba qua `/vet-repo` + sổ giấy phép.
- Dữ liệu giọng nói là dữ liệu cá nhân nhạy cảm: xin đồng ý, cho xóa, không dùng vào việc khác.
- Mọi tính năng chạy được từ CLI trước khi có giao diện.

## 7. Ngoài phạm vi (hiện tại)

- Ứng dụng di động; chỉnh sửa video kiểu timeline chuyên nghiệp; livestream.
