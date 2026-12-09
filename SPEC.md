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
| **Web** | Mở trang web → đăng nhập → dùng | Chạy trên server GPU của mình (chỉ khi sau này cần; hiện không định bán dịch vụ) |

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

## 8. Tiêu chí nghiệm thu (acceptance criteria)

> Mỗi bước roadmap chỉ được tick khi đạt tiêu chí của nó (xem Definition of Done trong
> [docs/PROCESS.md](docs/PROCESS.md)). Bước chưa có tiêu chí → viết vào đây **trước** khi code.

### 1.1 Viết kịch bản từ ý tưởng ✅

- Nhập một ý tưởng tiếng Việt → nhận kịch bản gồm tiêu đề và danh sách cảnh; mỗi cảnh có lời
  thoại tiếng Việt và mô tả hình tiếng Anh.
- Dùng được từ CLI (`shortvid script`) và phòng thử nghiệm (tab ① Kịch bản).
- Mỗi lần tạo được lưu thành một job trong thư mục dữ liệu, xem lại được trong Lịch sử.
- Ollama không chạy → báo lỗi dễ hiểu, không treo.

### 1.2 Kiểm tra và tự sửa kịch bản ✅

- Số cảnh nằm trong khoảng `scene_count` của mẫu (cảnh báo, không chặn).
- Không câu nào dài quá `max_words_per_sentence` (mặc định 20; cảnh báo, không chặn).
- Thời lượng đọc ước tính (tiếng Việt ~3 từ/giây) lệch tối đa ±25% so với độ dài yêu cầu
  (**chặn**: phải viết lại).
- Lời thoại không chứa chữ ngoài bảng chữ của ngôn ngữ đích, ví dụ chữ Nga hay chữ Hán trong
  tiếng Việt (**chặn**).
- JSON hỏng → viết lại. Tối đa 3 lần gọi model; hết lượt thì giữ bản tốt nhất và hiện rõ lỗi
  còn lại cho người dùng.
- Giao diện hiện: đạt hay chưa, thời lượng ước tính so với mục tiêu, số lần AI đã viết lại,
  danh sách cảnh báo.

### 1.3 Giọng đọc ✅

- Nhập một đoạn chữ tiếng Việt, chọn giọng có sẵn → nhận file WAV; trả về thời lượng thật
  (giây) và thời gian tạo.
- Từ một job đã có kịch bản: tạo audio cho **từng cảnh**, lưu vào
  `data/jobs/<job_id>/audio/scene_XX.wav`, ghi thời lượng vào `script.json`
  (`duration_s`, `audio_path`); làm lại được (resume) mà không tạo lại cảnh đã có.
- Dùng được từ CLI (`shortvid tts`) và phòng thử nghiệm (tab ② Giọng đọc): nghe thử ngay trên
  trình duyệt, chọn giọng từ danh sách, nút "Đọc toàn bộ kịch bản" cho job đang mở.
- Hiện nhãn quyền sử dụng của giọng và lý do (theo sổ giấy phép).
- Chạy được không cần GPU (đường ONNX/CPU); 45 giây audio tạo xong dưới 60 giây trên máy dev.
- Thiếu gói/model → báo lỗi dễ hiểu kèm lệnh cài, không làm sập server.

### 1.4 Phụ đề khớp giọng đọc ✅

- Từ một job đã có audio (bước 1.3): tạo phụ đề có **thời gian từng từ**, dùng đúng chữ của
  kịch bản (không dùng chữ ASR nghe ra), chia thành dòng ngắn theo `words_per_cue` của mẫu.
- Lưu `subtitles.json` (từng từ + từng dòng) và `subtitles.srt` trong thư mục job; thời gian
  tính trên **toàn video** (cảnh sau nối tiếp cảnh trước).
- Sai lệch thời gian mỗi dòng so với giọng đọc ≤ 0,3 giây (kiểm bằng tai trên giao diện + test
  tích hợp: thời điểm bắt đầu/kết thúc dòng nằm trong audio của cảnh).
- Có 2 cách căn: **Whisper** (chính xác, cần model) và **ước lượng** theo độ dài chữ (không
  cần tải gì, dùng khi thiếu model) — giao diện ghi rõ đang dùng cách nào.
- Dùng được từ CLI (`shortvid subtitles --job`) và tab ③ Phụ đề: phát audio, chữ đang đọc được
  tô sáng theo thời gian thật (karaoke), tải file `.srt`.
- Chạy được không cần GPU; kịch bản 45 giây căn xong dưới 30 giây trên máy dev.

### 1.5 Ảnh cho từng cảnh ✅

- Từ một job đã có kịch bản: tạo **1 ảnh/cảnh**, khung dọc **9:16** (768×1344 với model ~1 MP như FLUX/SDXL), từ
  `visual_prompt` của cảnh + phong cách hình của mẫu nội dung (`[visuals]` trong template).
- Ảnh do **ComfyUI** sinh (chạy riêng, gọi HTTP trên `127.0.0.1`, không nhúng code GPL vào
  app); workflow là file JSON trong `configs/workflows/`, tên model nằm trong profile/registry.
- ComfyUI chưa chạy hoặc thiếu model → báo lỗi dễ hiểu kèm cách bật, không sập server; có cách
  **ảnh tạm** (nền màu theo mô tả cảnh, không cần model) để các bước sau vẫn thử được.
- Lưu `images/scene_XX.png` trong thư mục job; chạy lại chỉ tạo ảnh cho cảnh mới/đổi mô tả;
  có thể **tạo lại một cảnh** (seed mới).
- Dùng được từ CLI (`shortvid images --job`) và tab ④ Ảnh: xem lưới ảnh theo cảnh, mô tả
  hình, nút tạo lại từng ảnh, nhãn quyền sử dụng của model ảnh (FLUX.1 schnell: 🟢 thương mại, Apache-2.0; nếu đổi sang
  SDXL thì 🟡 có điều kiện — OpenRAIL++ cấm một số mục đích, phải báo cho người dùng).
- Máy dev (RTX 4070 8GB): một ảnh FLUX schnell (4 bước) xong dưới 60 giây sau khi model đã nạp.

### S.7 Kể đúng thứ tự như nguồn

Người soát (S.5) xét từng câu nên không thấy câu đúng nhưng đặt sai chỗ, ví dụ "Khởi nghĩa thắng
lợi, Trưng Trắc làm vua" đứng sau trận Lãng Bạc (2026-12-09) — với lịch sử, đảo thứ tự là kể sai.

- [x] Có nguồn → code ghép mỗi câu kể (trừ cảnh mở đầu và câu hỏi) với câu nguồn giống nhất (≥ 40%
  cặp từ; hòa thì lấy câu nguồn được kể đủ hơn, vẫn hòa thì bỏ qua); câu nằm ngoài chuỗi dài nhất
  đúng thứ tự nguồn, và đứng sau một việc xảy ra muộn hơn từ 2 câu nguồn trở lên = sai thứ tự.
- [x] Câu sai thứ tự được **code chuyển** về ngay sau câu kể việc trước nó (giữ nguyên chữ, nên
  kết quả người soát vẫn đúng); còn sót thì lỗi chặn `out_of_order` để model sắp lại.
- [x] Lệch một bước (ví dụ câu kết "chấm dứt Bắc thuộc" sau "Năm 939…") không bị báo.
- [x] Trên 18 kịch bản thật đã có: chuyển đúng cả 4 lỗi thật, không báo nhầm.
- [x] Chọn bản tốt nhất: bản có câu sai sự thật luôn xếp sau bản chỉ sai thứ tự/độ dài.

### S.6 Độ dài vừa với nguồn

Có nguồn thì kịch bản ra rất ngắn (13–28 giây khi chọn 40–45): nguồn thử chỉ 110–140 từ, model
dùng 50–75% số ý, người soát cắt thêm (đo 2026-12-09).

- [x] Ước lượng số giây nguồn đủ để kể: số từ của nguồn (bỏ dòng ghi tên nguồn) × `retell_ratio`
  ÷ tốc độ đọc; cấu hình trong `configs/safety/grounding.toml`.
- [x] Độ dài người dùng chọn dài hơn mức đó → hạ xuống mức đó (không dưới `min_seconds`), lưu độ
  dài đã chọn trong job, và hiện cảnh báo rõ ràng ở CLI, API và phòng thử nghiệm: "nguồn chỉ đủ cho
  khoảng X giây … muốn dài hơn hãy dán nguồn dài hơn".
- [x] Prompt có nguồn dặn kể đủ mọi ý của nguồn theo đúng thứ tự; kịch bản ngắn hơn mục tiêu mà
  còn câu nguồn chưa kể (dưới 30% cặp từ có trong kịch bản) → lỗi chặn `missing_ideas` trích
  nguyên các câu đó để model thêm vào (câu thêm vẫn qua người soát S.5).
- [x] Thử thật: Bạch Đằng và Hai Bà Trưng với nguồn — kịch bản đạt gần độ dài đã hạ (cảnh báo
  "quá ngắn" ít hơn trước), không thêm câu sai.

### S.5 Soát nghĩa từng câu so với nguồn

Lớp thứ hai sau S.3: bắt câu đúng tên, đúng số nhưng sai việc hoặc đổi nghĩa. Ví dụ nguồn viết "chấm dứt hơn một nghìn năm Bắc thuộc", còn kịch bản viết "tự chủ suốt hơn một nghìn năm". Chủ dự án chọn dùng chính qwen3:8b (2026-12-09), không tải thêm model.

- [x] Có nguồn → model đọc lại từng câu so với nguồn, chọn: đúng nguồn / thêm ngoài nguồn / trái
  nguồn, kèm bằng chứng chép từ nguồn và lý do.
- [x] Câu hỏi (kể cả câu mở đầu) cũng được soát theo điều nó ngầm coi là đúng: "Hai Bà Trưng đánh
  bại quân Đông Hán thế nào?" bị đánh dấu (nguồn: Hai Bà thua), "…có ý nghĩa gì?" thì qua
  (thêm 2026-12-09).
- [x] Câu "thêm ngoài nguồn" hoặc "trái nguồn" → code tự cắt câu đó (các câu còn lại đã được soát
  đúng nguồn), miễn còn ≥ 60% số câu (`min_kept_share`); cắt nhiều hơn → lỗi chặn
  `unsupported_sentence` (trích nguyên câu + cảnh + lý do) để model viết lại.
- [x] Người soát chạy ở MỌI lần viết, theo nhóm 4 câu, để bản được giữ luôn đã qua soát.
- [x] Có nguồn thì dùng kế hoạch cảnh riêng `[source_mode]` (Mở đầu → Bối cảnh → Diễn biến → Kết),
  không có cảnh "hiểu lầm" hay câu kết "ý nghĩa"; mỗi cảnh 1..N câu, không ép đủ số câu.
- [x] Ý tưởng nhạy cảm mà hết số lần viết vẫn còn câu bị đánh dấu → dừng, không làm video (như S.3).
- [x] Kết quả soát (câu bị đánh dấu, lý do) lưu trong `attempts` của job để tra lại.
- [x] Tắt được bằng `check_sentences = false` trong `configs/safety/grounding.toml`; writer không
  có khả năng soát (ví dụ model giả của CI) thì bỏ qua.
- [x] Thử thật: trên 3 kịch bản Bạch Đằng cũ, bắt được câu "tự chủ suốt hơn một nghìn năm"; chạy
  trọn vòng 3 lần, ghi lại bao nhiêu lần qua / dừng và độ khắt khe.
- Giới hạn đã biết: model tự soát bài của chính nó, có thể bỏ sót hoặc quá khắt khe (đánh dấu cả
  câu tóm tắt đúng). Đây là lớp thêm, không thay việc người đọc lại trước khi đăng.

### S.3 Chế độ bám nguồn

- Người dùng dán **nội dung nguồn** (đoạn văn từ sách giáo khoa, báo chính thống, trang cơ quan
  nhà nước…) vào ô "Nguồn tham khảo" (CLI: `--source-file <file .txt>`; API: trường `source`).
  Nguồn được lưu trong job (`request.source`) để tra lại sau.
- Nguồn dài 200–6000 ký tự. Ngắn hơn → từ chối, nói rõ "nguồn quá ngắn"; dài hơn → API/CLI báo
  lỗi, giao diện giới hạn ô nhập.
- Có nguồn đủ dài thì ý tưởng nhạy cảm (S.2) **được viết**, nhưng:
  - Prompt yêu cầu chỉ dùng thông tin trong nguồn, nguồn không đủ thì viết ngắn hơn; không đưa
    kịch bản mẫu vào (nhường chỗ cho nguồn); mở rộng ngữ cảnh model để nguồn không bị cắt.
  - **Hậu kiểm bằng code** (không nhờ model tự kiểm): mọi con số và mọi tên riêng (cụm chữ viết
    hoa) trong kịch bản phải có trong nguồn; từ nhạy cảm (S.2) phải có trong nguồn. Thiếu → lỗi
    chặn `unsourced_detail` / `sensitive_claim`, model viết lại. Một số tên chung luôn được dùng
    (vd. "Việt Nam", "Tết") nằm trong `configs/safety/grounding.toml`.
  - Có nguồn thì kịch bản ngắn hơn mục tiêu chỉ là cảnh báo (ngắn hơn còn hơn bịa).
  - Ý tưởng nhạy cảm mà sau hết số lần viết vẫn còn chi tiết ngoài nguồn → dừng, không làm video.
- Giới hạn đã biết (ghi trong giao diện/tài liệu): hậu kiểm chỉ bắt tên, số, năm; **không** bắt
  được câu dùng đúng tên nhưng sai hành động. Người dùng vẫn phải đọc lại kịch bản.
- Thử: Bạch Đằng + đoạn nguồn về trận Bạch Đằng 938 → viết được, tên người chỉ huy đúng như nguồn;
  cùng ý tưởng không có nguồn → vẫn bị từ chối như S.2.

### S.2 Nhận ra chủ đề nhạy cảm, không có nguồn thì không viết

- Danh sách dấu hiệu nằm trong `configs/safety/sensitive_topics.toml` (sửa file, không sửa
  code): bốn nhóm **lịch sử**, **chính trị**, **tôn giáo**, **truyền thuyết – cổ tích** (thêm 2026-12-09), mỗi nhóm một danh sách từ/cụm (regex),
  và một mốc năm (`max_history_year`): "năm 938", "thế kỷ X", "40 TCN"… có năm không lớn hơn
  mốc này thì tính là lịch sử.
- Ý tưởng chạm một nhóm → **không tạo job, không gọi model**. Người dùng nhận thông báo tiếng
  Việt dễ hiểu: nhóm nào, từ nào khiến bị chặn, vì sao (tránh sai sự thật), cách làm tiếp (đổi
  ý tưởng sang chủ đề đời thường, hoặc chờ chế độ có nguồn tham khảo — S.3).
  - CLI (`script`, `make`) in thông báo và trả mã lỗi 2, không gợi ý `--resume`.
  - API (`/api/script`, `/api/make`) trả 422 kèm thông báo; phòng thử nghiệm hiển thị thông báo đó.
- Kịch bản của ý tưởng bình thường mà model tự chèn chi tiết nhạy cảm (vd. "vua Hùng", "năm
  938") → lỗi chặn `sensitive_claim`, model phải viết lại bỏ chi tiết đó. Viết hết số lần mà
  vẫn còn → job thất bại với thông báo rõ, **không làm tiếp** thành video.
- `make --resume` một job cũ có ý tưởng nhạy cảm cũng bị chặn.
- Kịch bản mẫu (Q.3) không được chứa chi tiết nhạy cảm (test kiểm tra).
- Eval: ý tưởng bị từ chối ghi là "bị từ chối", không tính là lỗi và không tính vào tỉ lệ đạt.
- Thử: "Chiến thắng Bạch Đằng năm 938" → bị chặn; "5 mẹo ngủ ngon" → vẫn viết bình thường.

### S.1 Chống bịa ở mọi chủ đề

- Template không còn luật nào khuyến khích "thêm chi tiết" chỉ để đủ độ dài. Thay vào đó có
  luật: chỉ nói điều chắc chắn; không chắc thì nói chung chung hoặc bỏ; ngắn hơn còn hơn bịa;
  không tự đặt tên quán, địa chỉ, quãng đường, giá tiền, nguyên liệu, con số mà ý tưởng không nêu.
- Nhiệt độ khi viết lấy từ `[script] temperature` của template (mặc định 0.7 nếu không có);
  hai template có sẵn dùng 0.3. Viết lần đầu và viết lại đều dùng cùng giá trị.
- Kiểm tra có thêm lỗi giọng văn "so sánh nhất không có căn cứ" ("đẹp nhất", "ngon nhất"...).
- Đo bằng `shortvid eval --repeat 2`: tỉ lệ đạt không thấp hơn lần đo Q.3 (70%) quá 10 điểm;
  ChatGPT và Gemini chấm lại 5 kịch bản cùng ý tưởng, điểm "chính xác" trung bình phải tăng.

### Q.3 Kịch bản mẫu (few-shot) cho từng thể loại ✅

- Mỗi template có **3–5 kịch bản mẫu** trong `configs/examples/<template>/`, mỗi mẫu một file
  TOML: ý tưởng, độ dài, `status` (`approved` = chủ dự án đã duyệt, `draft` = nháp), tác giả,
  các cảnh (mỗi cảnh một danh sách câu).
- `[script] examples = N` trong template: N mẫu được gửi cho model dưới dạng các **lượt hội
  thoại trước** yêu cầu thật (người dùng nêu ý tưởng → AI trả JSON mẫu), không dán vào giữa
  luật trong prompt. Chọn mẫu theo thứ tự: đã duyệt trước, sau đó độ dài gần nhất với yêu
  cầu, rồi tên file. `examples = 0` hoặc không có mẫu → prompt như cũ.
- Mỗi mẫu đi kèm template phải:
  - qua kiểm tra kịch bản (1.2) mà không có lỗi hay cảnh báo nào;
  - đúng số cảnh và số câu theo kế hoạch cảnh của độ dài đó;
  - không trùng chủ đề với bộ đo `configs/eval/ideas.toml`.
  Có test kiểm tra cả ba điều này.
- File mẫu hỏng (thiếu ý tưởng, cảnh rỗng, `status` sai) → báo lỗi rõ tên file.
- Đo bằng `shortvid eval --repeat 2` trước/sau. Mục này chỉ tick khi chủ dự án đã đọc và duyệt
  (`status = "approved"`) hoặc thay mẫu bằng kịch bản của mình.

### Q.2 Template kịch bản kỹ hơn cho từng thể loại ✅

- Template `default` và `education` mô tả rõ hơn: **người xem**, giọng văn, **các phần** của
  kịch bản kèm tỉ lệ thời lượng (`[[script.sections]]`: tên, tỉ lệ, cách viết), **mẫu câu mở
  đầu** tự nhiên (không số liệu bịa), cách **kết thúc**, quy tắc sự thật, **cụm từ cấm**
  (`banned_phrases`: "Bạn có biết", "Hãy thử ngay hôm nay"…), quy tắc **mô tả hình** (tiếng Anh,
  đúng bối cảnh Việt Nam, đúng thời đại, không chữ/cờ sai thời đại).
- Prompt tự tính **kế hoạch cảnh** từ độ dài mục tiêu: số cảnh cố định, mỗi cảnh đúng N câu
  (`sentences_per_scene`), cảnh nào thuộc phần nào ("Cảnh 1: Mở đầu…, Cảnh 2–5: …"). Số cảnh
  và số câu mỗi cảnh được **ép bằng schema JSON** gửi cho Ollama (mỗi cảnh là danh sách câu);
  câu thiếu dấu chấm được tự thêm, nhãn "Cảnh N:" lọt vào lời thoại được tự xóa. Template cũ
  chỉ có `structure` (danh sách chữ) vẫn chạy như trước.
- Template bật `forbid_repeats`: một câu lặp lại nguyên văn ở cảnh khác → lỗi **chặn**.
- Thể loại bật `key_facts`: model liệt kê 3–5 sự thật chắc chắn (tên người, năm, địa danh…)
  **trước** khi viết cảnh, và chỉ dùng các sự thật đó.
- Kiểm tra tự động mới (1.2): lời thoại chứa cụm từ cấm của template → lỗi **chặn**, AI viết lại
  câu đó bằng chi tiết cụ thể. Mô tả hình gửi cho model ảnh được **bỏ dấu tiếng Việt** ("Bạch
  Đằng" → "Bach Dang") để model ảnh không vẽ chữ lỗi.
- Đo bằng `shortvid eval` (Q.1) trước/sau trên cùng bộ 10 ý tưởng; kết quả so sánh ghi vào
  roadmap. Đạt khi: **không chỉ số nào kém đi rõ rệt** ngoài thời gian, và độ dài lệch mục tiêu
  hoặc tỉ lệ đạt kiểm tra **tốt hơn** mốc; chủ dự án đọc thử vài kịch bản và thấy hay hơn.
- Ý kiến tham khảo từ ChatGPT và Gemini (2026-12-09) được tóm tắt trong
  `context/script-quality.md`.

### Q.1 Bộ đo chất lượng ✅

- Bộ ý tưởng mẫu cố định `configs/eval/ideas.toml` có **10 ý tưởng** tiếng Việt, đủ thể loại
  (mẹo sống, kiến thức, địa điểm, tài chính, sức khỏe, ẩm thực, lịch sử, công nghệ…), mỗi ý tưởng
  có mẫu nội dung và độ dài mục tiêu. Chỉ thêm ý tưởng ở cuối, không sửa ý tưởng cũ.
- `shortvid eval` chạy cả bộ với profile đang chọn, ở 2 mức: `--stage script` (mặc định, chỉ
  kịch bản — nhanh, dùng cho Q.2–Q.4) và `--stage full` (làm trọn video — dùng cho Q.5–Q.9).
  `--limit N` chạy N ý tưởng đầu, `--repeat N` chạy mỗi ý tưởng N lần (giảm may rủi của AI),
  `--label "..."` ghi chú thay đổi đang đo.
- Mỗi lần chạy lưu ở `<thư mục dữ liệu>/eval/<run_id>/` (job riêng, **không** lẫn vào Lịch sử
  job thường): `report.json` gồm thông tin lần chạy (profile, model, nhãn, mức, commit git) và
  số đo **tự động** từng ý tưởng — đạt kiểm tra kịch bản không, số lỗi chặn/cảnh báo, thời lượng
  ước tính và **% lệch** so với mục tiêu, số cảnh, số lần AI viết, thời gian; mức `full` thêm
  thời lượng video thật và % lệch, ảnh tạm/phụ đề ước lượng (cảnh báo), thời gian từng bước, nhãn
  quyền sử dụng. Một ý tưởng lỗi được ghi lại và **không** dừng cả bộ.
- Kèm **phiếu chấm tay** `scores.toml`: mỗi ý tưởng một điểm 1–5 (0 = chưa chấm) + ghi chú, để
  chủ dự án chấm cái máy không đo được (kịch bản có hay, có cuốn không).
- Tổng kết lần chạy: tỉ lệ đạt kiểm tra, % lệch độ dài trung bình, số lần viết trung bình, thời
  gian trung bình, số lỗi, điểm chấm tay trung bình (nếu có).
- **So sánh trước/sau:** cuối mỗi lần chạy tự so với lần chạy trước **cùng mức**; `shortvid eval
  --compare A [B]` so 2 lần bất kỳ (mặc định B = lần mới nhất). Bảng so sánh ghi rõ chỉ số nào
  **tốt lên / kém đi** và so từng ý tưởng. `shortvid eval --list` liệt kê các lần chạy.
- Logic đo, tổng kết, so sánh nằm trong `shortvid.core` (chỉ thư viện chuẩn), có unit test;
  chạy thử cả bộ bằng profile `ci` (model giả) trong test.
- Đây là công cụ cho chủ dự án (dòng lệnh), chưa cần tab trên phòng thử nghiệm.

### 1.13 Thư viện nhạc có giấy phép (tùy chọn) ✅

- Người dùng chép bài nhạc (`.mp3`, `.wav`, `.m4a`, `.ogg`, `.flac`) vào **thư mục nhạc**
  `<thư mục dữ liệu>/music-library/` (máy dev: `data/music-library/`). Mỗi bài cần một **phiếu
  giấy phép** cùng tên `<bài>.license.toml`: tên bài, tác giả, nguồn (trang tải), giấy phép,
  `commercial` (yes/conditional/no/unknown), câu ghi công (nếu có), tâm trạng, ngày kiểm tra.
- `shortvid music --library` liệt kê từng bài: đủ phiếu hay thiếu, nhãn 🟢/🟡/🔴, lỗi phiếu
  (thiếu trường, giá trị sai). Bài **không có phiếu không bao giờ được dùng**.
  `shortvid music --library-template <bài>` tạo sẵn phiếu mẫu để điền.
- Chọn nguồn nhạc cho từng video: `--music-source library` (hoặc `synth`, mặc định theo
  profile) ở `music`, `video`, `make`; API + tab ⑤ có ô chọn nguồn. Bài được chọn theo tâm
  trạng (cố định theo job, đổi bài được bằng `--force`); nhạc lặp lại nếu ngắn hơn video, mờ
  dần ở cuối, ducking như nhạc tự tạo.
- Nhãn video (1.11) dùng **phiếu của đúng bài đã dùng**: `no` → 🟡, `unknown` → 🔴, có câu ghi
  công → hiện trong "Cần ghi công" (file `.rights.json`, CLI, giao diện); phiếu chưa có nguồn
  hoặc ngày kiểm tra → cảnh báo "chưa xác minh".
- Ghi chép nghiên cứu nguồn nhạc (Pixabay, YouTube Audio Library, FMA/CC, Mixkit,
  Incompetech, TikTok CML) ở `context/music-sources.md` + hướng dẫn tiếng Việt cách điền phiếu.
  Nhạc AI (ACE-Step) **không** làm ở bước này (cần `/vet-repo` + tải model, hỏi chủ dự án).

### 1.11 Nhãn quyền sử dụng của từng video ✅

- Mỗi lần ghép video xong, ứng dụng tính **một nhãn** 🟢/🟡/🔴 từ các thành phần **thật sự đã
  dùng** cho video đó: model viết kịch bản, giọng đọc, cách làm phụ đề, nguồn ảnh **từng cảnh**
  (AI hoặc ảnh tạm), nhạc nền (nếu có), font, công cụ ghép và phần mềm chạy kèm của profile.
- Quy tắc (§4, nhãn thấp nhất thắng): thành phần `unknown`, chỉ để kiểm thử (`test_only`) hoặc
  **không có trong** `registry/licenses.toml` → 🔴; `no` → 🟡; `yes` → 🟢; `conditional` → 🟢
  **có điều kiện** (liệt kê điều kiện; nếu chưa `verified` thì kèm cảnh báo "chưa xác minh").
  Riêng **phần mềm chạy trên máy** (công cụ ghép, phần mềm chạy kèm — vd. FFmpeg, ComfyUI GPL):
  điều kiện giấy phép chỉ ràng buộc việc phân phối phần mềm, không ràng buộc video → không làm
  video thành "có điều kiện" (nhưng `unknown`/`no`/thiếu trong sổ vẫn hạ nhãn).
- Ghi file `video/<chất lượng>.rights.json` cạnh video (vd. `video/final.rights.json`): nhãn,
  thành phần gây giới hạn, danh sách mọi thành phần (vai trò, tên, giấy phép, `commercial`,
  đã xác minh chưa, giải thích tiếng Việt), việc cần ghi công, cảnh báo kênh bật kiếm tiền =
  thương mại, gợi ý gắn nhãn "nội dung do AI tạo", và câu "không phải tư vấn pháp lý".
- CLI `shortvid video` và `shortvid make` in nhãn + lý do (thành phần gây giới hạn) + đường dẫn
  file `.json`.
- API trả nhãn trong dữ liệu video của job; phòng thử nghiệm (tab ⑤ và khung "Làm trọn video")
  hiện nhãn, lý do và danh sách thành phần (bấm để xem).
- Video làm bằng profile `ci` (model giả) ra 🔴; video làm bằng profile `standard` với FLUX +
  VieNeu ra 🟢 có điều kiện. Logic tính nhãn nằm trong `shortvid.core` (chỉ thư viện chuẩn),
  có unit test.

### 1.10 Kiểm thử end-to-end với model giả ✅

- Một lệnh `uv run pytest -m e2e` chạy **trọn pipeline thật** (CLI, use case, API, FFmpeg) từ
  ý tưởng ra MP4 mà **không cần model, GPU hay mạng**, trong khoảng 10 giây.
- Kiểm tra: video H.264 + AAC dọc đúng kích thước, dài bằng giọng đọc (lệch < 0,15 s), có
  tiếng; mọi file của từng bước có trong thư mục job; lỗi ở bước ghép rồi làm tiếp thì chỉ làm
  lại bước đó; chạy qua API nền cũng ra video.
- Model giả nằm trong profile riêng `ci` (đánh dấu **chỉ để kiểm thử**, 🔴 không dùng thương
  mại), không hiện trong lựa chọn model của các profile thật; kiểm tra giấy phép thương mại bỏ
  qua profile này.
- CI (GitHub Actions) cài FFmpeg rồi chạy cả unit test và e2e.

### 1.9 Làm tiếp từ bước lỗi ✅

- Job bị lỗi (hoặc bị dừng vì tắt server) **làm tiếp được** sau khi sửa nguyên nhân: các bước
  đã xong và còn hợp lệ được bỏ qua (hiện "có sẵn"), chỉ làm từ bước chưa xong; giọng và ảnh dùng
  lại từng cảnh đã có.
- Bước đã xong nhưng không còn hợp lệ (vd. đọc lại giọng → phụ đề và video cũ) thì làm lại.
- Dùng lại tùy chọn của lần chạy trước (giọng, ảnh, chất lượng, nhạc); CLI cho đổi bằng cờ.
- CLI: `shortvid make --resume <job>`; khi lỗi, lệnh in sẵn câu lệnh làm tiếp. Phòng thử
  nghiệm: nút **"▶ Làm tiếp"** ở bảng tiến độ, mở được từ lịch sử.

### 1.8 Làm trọn video bằng một lệnh ✅

- `shortvid make "ý tưởng"` chạy lần lượt: kịch bản → giọng đọc → phụ đề → ảnh → nhạc + ghép,
  ra `video/final.mp4`; mọi bước lưu trong **một thư mục job** như khi làm từng bước.
- Thấy được **tiến độ**: bước đang chạy, cảnh thứ mấy (giọng, ảnh), thời gian từng bước; lưu ở
  `job.json` (`run`) để giao diện theo dõi.
- Có vấn đề nhưng vẫn làm được (ComfyUI chưa bật → ảnh tạm, Whisper lỗi → phụ đề ước lượng,
  kịch bản chưa đạt kiểm tra) → làm tiếp và **cảnh báo rõ**. Lỗi thật → dừng, ghi bước lỗi +
  thông báo; các bước đã xong vẫn giữ nguyên.
- Tùy chọn: mẫu nội dung, độ dài, model viết, giọng, cách làm ảnh, chất lượng, nhạc.
- Phòng thử nghiệm: nút **"Làm trọn video"** ở tab ① chạy nền (một video một lúc), hiện tiến
  độ từng bước, xem và tải video khi xong; mở lại trang vẫn theo dõi tiếp.

### 1.7 Nhạc nền ✅

- Video có **nhạc nền** hợp tâm trạng của mẫu nội dung (`[music] mood` trong template); người
  dùng đổi được tâm trạng hoặc chọn **không có nhạc**.
- Nguồn nhạc phải có quyền dùng thương mại rõ ràng (mục trong `registry/licenses.toml`); bản đầu:
  nhạc **do ứng dụng tự tạo** bằng FFmpeg (không mẫu thu âm, không bài của người khác) → 🟢.
- **Ducking**: khi có lời đọc nhạc tự nhỏ lại (đo trên video thật: thấp hơn ≥ 5 dB so với lúc
  nghỉ), lời đọc luôn nghe rõ; nhạc vào/ra nhẹ (fade) ở đầu và cuối video.
- Dùng được từ CLI (`shortvid music --job`, `shortvid video --music <tâm trạng|none>`) và tab ⑤:
  chọn tâm trạng, **nghe thử nhạc riêng**, ghép video; đổi nhạc làm video cũ bị đánh dấu "cần
  ghép lại".
- Máy dev: tạo 1 phút nhạc dưới 10 giây.

### 1.6 Ghép video ✅

- Từ một job đã có **ảnh (1.5) + giọng đọc (1.3) + phụ đề (1.4)**: xuất `video/final.mp4` dọc
  **1080×1920, 30 fps**, H.264 + AAC, mở được trên điện thoại và đăng thẳng TikTok/Reels/Shorts.
- Mỗi cảnh hiện đúng trong khoảng thời gian giọng đọc của cảnh đó (lệch ≤ 0,1 giây so với
  `subtitles.json`); tổng độ dài video = độ dài audio.
- Ảnh tĩnh có chuyển động **Ken Burns** (zoom/pan chậm, đổi hướng giữa các cảnh, không giật);
  **chuyển cảnh mượt** (mờ dần ~0,4 s); **chỉnh màu nhẹ** (tương phản/độ bão hòa).
- **Phụ đề cháy chữ kiểu karaoke**: chữ của kịch bản, chữ đang đọc được tô màu theo thời gian
  từng từ của 1.4; font **hiển thị đúng dấu tiếng Việt** (Be Vietnam Pro), viền đậm dễ đọc trên
  mọi nền, nằm ở phần dưới khung (tránh nút của TikTok/Reels).
- Thiếu bước nào thì báo rõ bước đó (kèm tab cần làm), không sập server.
- Dùng được từ CLI (`shortvid video --job`) và tab ⑤ Ghép video: xem video ngay trên trang,
  tải file `.mp4`; có chế độ **xem nhanh** (720×1280, nhanh hơn) và **bản cuối** (1080×1920).
- Máy dev: video 45 giây bản cuối xong dưới 90 giây.
