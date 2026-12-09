# Changelog

Định dạng theo [Keep a Changelog](https://keepachangelog.com/), phiên bản theo [SemVer](https://semver.org/).

## [Unreleased]

### Changed
- S.1: chống bịa chi tiết ở mọi chủ đề.
  - Bỏ luật "thêm chi tiết thật (giờ giấc, dụng cụ, nguyên liệu)" để đủ độ dài; thay bằng
    "chỉ nói điều chắc chắn, ngắn hơn còn hơn bịa" và cấm tự đặt tên quán, giá, nguyên liệu, con số.
  - `[script] temperature` trong template (mặc định 0.7; hai template có sẵn dùng 0.3),
    dùng cho cả viết lần đầu và viết lại.
  - Lỗi giọng văn mới: so sánh nhất không có căn cứ ("đẹp nhất", "ngon nhất"...).

### Added
- S.7: kiểm tra thứ tự kể. `grounding.out_of_order` ghép câu kể với câu nguồn (cặp từ) và tìm
  câu đặt sau một việc xảy ra muộn hơn ≥ 2 câu nguồn (trừ cảnh mở đầu, câu hỏi) → lỗi chặn
  `out_of_order` để model sắp lại. Câu sai chỗ được code chuyển về đúng chỗ
  (`grounding.misplaced_sentences`, `script_check.move_sentences`, `services.fix_order`);
  hòa khi ghép câu thì không chuyển. Khi chọn bản tốt nhất, bản có câu sai sự thật luôn xếp sau.
- S.6: độ dài vừa với nguồn. `grounding.source_words` / `source_seconds` / `fitted_seconds`
  ước lượng số giây nguồn đủ kể (`retell_ratio`, `min_seconds` trong
  `configs/safety/grounding.toml`); chọn dài hơn thì job được làm theo độ dài đã hạ, lưu
  `requested_seconds`, và kịch bản kèm cảnh báo `source_short` (CLI, API, phòng thử nghiệm).
  Prompt có nguồn dặn kể đủ mọi ý theo đúng thứ tự; `grounding.uncovered_ideas` tìm câu nguồn
  chưa được kể → lỗi chặn `missing_ideas` khi kịch bản còn ngắn.
- S.5: người soát đọc cả câu hỏi (kể cả câu mở đầu), xét điều câu hỏi ngầm coi là đúng — câu
  "Hai Bà Trưng đánh bại quân Đông Hán thế nào?" từng lọt vì câu hỏi không được soát.
- S.5: soát nghĩa từng câu so với nguồn.
  - `ScriptWriter` có thể có thêm `check_against_source` (Protocol `SourceChecker`, không bắt
    buộc); adapter Ollama soát theo nhóm 4 câu, temperature 0, trả bằng chứng + lý do + kết luận
    (`grounding.SentenceVerdict`).
  - Câu "thêm ngoài nguồn" / "trái nguồn" bị cắt (`script_check.drop_sentences`) nếu còn
    ≥ `min_kept_share` câu; nếu không → lỗi chặn `unsupported_sentence` để viết lại. Ý tưởng nhạy
    cảm còn câu sai sau mọi lần viết → dừng.
  - Có nguồn: kế hoạch cảnh + câu kết lấy từ `[source_mode]` trong `configs/safety/grounding.toml`
    (`grounding.source_mode_template`), bỏ kiểu mở đầu của mẫu; mỗi cảnh 1..N câu.
  - Job lưu kết quả soát (`source_check`, `cut_sentences`) và cả các lần viết khi bị dừng
    (`SensitiveTopicError.attempts`); thông báo dừng chỉ nêu từ nhạy cảm không có trong nguồn.
- Chủ đề nhạy cảm thêm nhóm "truyền thuyết, cổ tích" (Thánh Gióng, Sơn Tinh, Lạc Long Quân, Âu Cơ,
  Lang Liêu, Mỵ Châu – Trọng Thủy, Tấm Cám…): ý tưởng "truyện cổ tích thánh giống" từng lọt và
  bị model bịa thành truyện khác; giờ cần nguồn như lịch sử.
- S.3: chế độ bám nguồn.
  - `VideoRequest.source` (mặc định rỗng, không phá adapter cũ); ô "Nguồn tham khảo" trên phòng
    thử nghiệm, `--source-file` cho `script`/`make`, trường `source` cho `/api/script`, `/api/make`.
  - Nguồn 200–6000 ký tự cho phép viết chủ đề nhạy cảm; nguồn lưu trong job.
  - Prompt chỉ cho dùng thông tin trong nguồn, không gửi kịch bản mẫu, `num_ctx` 8192.
  - `shortvid.core.grounding`: hậu kiểm con số + tên riêng phải có trong nguồn
    (`unsourced_detail`); từ nhạy cảm có trong nguồn thì không bị chặn; có nguồn thì kịch bản
    ngắn chỉ là cảnh báo. `configs/safety/grounding.toml`: tên chung luôn được dùng.
- S.2: chủ đề nhạy cảm (lịch sử, chính trị, tôn giáo) không có nguồn thì không viết.
  - Danh sách dấu hiệu trong `configs/safety/sensitive_topics.toml` (regex + mốc năm),
    bộ nhận diện `shortvid.core.sensitive` (stdlib).
  - Ý tưởng chạm chủ đề → từ chối trước khi tạo job hay gọi model, kèm lý do và cách làm tiếp;
    CLI trả mã 2, API trả 422, phòng thử nghiệm hiện thông báo. `make --resume` job cũ cũng bị chặn.
  - Kịch bản tự chèn chi tiết nhạy cảm → lỗi chặn `sensitive_claim`, model viết lại; còn sau
    hết số lần viết → dừng, không làm tiếp thành video.
  - Eval ghi "từ chối", không tính là lỗi và không tính vào tỉ lệ đạt.
  - Gỡ kịch bản mẫu `education/hai-ba-trung` (lịch sử, không nguồn); thêm mẫu
    `education/hanh-tay-cay-mat` (chủ dự án đã duyệt).
- Q.3: kịch bản mẫu (few-shot) cho từng template.
  - Mẫu nằm trong `configs/examples/<template>/`, mỗi mẫu một file TOML, có `status`
    approved/draft. Có 3 mẫu cho `default` và 3 cho `education` (Claude viết, chủ dự án duyệt).
  - `[script] examples = 2`: mẫu được đưa vào dưới dạng **lượt hội thoại trước** (người dùng
    nêu ý tưởng → AI trả JSON), không nhét vào giữa luật. Khi nhét vào luật, model 8B chép
    nguyên câu của mẫu sang bài khác (3/20 bài).
  - Test bắt buộc mỗi mẫu qua kiểm tra kịch bản, đúng kế hoạch cảnh, và không trùng chủ đề
    bộ đo.
  - Đo `--repeat 2` (20 kịch bản), so với lúc chưa có mẫu:
    - Giọng AI mỗi bài: 0,45 → 0,35.
    - Câu mở đầu lặp: 0,40 → 0,20.
    - Số lần viết: 1,95 → 1,75.
    - Thời gian: 27,5 → 25 s.
    - Đạt kiểm tra: 80% → 70%.
    - Lệch độ dài: 11% → 15%.
    - Không còn bài nào chép câu của mẫu.
- Lời khuyên sửa lỗi câu mở đầu lặp không còn bảo dùng "nó" (model viết 6 câu "Nó kêu…").

### Added
- Kiểm tra "giọng AI" tiếng Việt cho kịch bản (Q.2b). Template có `[[script.ai_tells]]`: mẫu
  regex, số lần được dùng (`max`), cách sửa (`fix`). Có 16 mẫu, ví dụ "không chỉ… mà còn",
  "cột mốc quan trọng", "trải nghiệm đáng nhớ", "giúp bạn" lặp lại, quá nhiều câu hỏi.
  `max_same_opening` giới hạn số câu mở đầu bằng cùng hai từ. Vượt giới hạn → lỗi chặn, AI
  viết lại; prompt cũng liệt kê các mẫu này. Ý tưởng lấy từ blader/humanizer (MIT, chỉ lấy ý),
  ChatGPT + Gemini, và lỗi thấy trong lần đo trước. `max_same_opening = 4` (mức 3 làm nhiều
  bài trượt mà không giúp gì thêm). Đo `--repeat 2` (20 kịch bản) so với mốc Q.2:
  - Dấu hiệu giọng AI mỗi bài (không tính "?"): 1,4 → 0,45.
  - Câu mở đầu lặp mỗi bài: 1,1 → 0,4.
  - Lệch độ dài: 12,4% → 11,0%.
  - Đạt kiểm tra: 90% → 80%.
  - Thời gian: 23 → 27,5 s.

### Changed
- Bước Q.2: template kịch bản kỹ hơn — `default` và `education` có người xem, các phần kịch
  bản kèm tỉ lệ (`[[script.sections]]`), số câu mỗi cảnh, mẫu câu mở đầu, cách kết thúc, quy tắc
  sự thật, cụm từ cấm (`banned_phrases`), `key_facts` và quy tắc mô tả hình (`[visuals] rules`).
  Prompt tự tính kế hoạch cảnh (`script_check.scene_plan`: số cảnh, cảnh nào thuộc phần nào);
  template cũ chỉ có `structure` vẫn chạy. Schema JSON gửi Ollama tính theo template
  (`llm_ollama.script_schema`): `key_facts` trước các cảnh, số cảnh cố định, mỗi cảnh là danh
  sách đúng N câu; câu thiếu dấu chấm được thêm, nhãn "Cảnh N:" bị xóa. Kiểm tra mới: cụm từ
  cấm và (với `forbid_repeats`) câu lặp lại → lỗi chặn, AI viết lại. Model giả của profile `ci`
  không còn lặp câu. Đo so với mốc Q.1: đạt kiểm tra 80% → 90%, độ dài lệch 16,3% → 12,4%. Mô tả hình gửi model
  ảnh được bỏ dấu tiếng Việt (`visuals.ascii_fold`). Tham khảo ý kiến ChatGPT + Gemini, ghi ở
  `context/script-quality.md`.

### Fixed
- CI: test "thư viện nhạc trống" không còn cần FFmpeg (CI cài FFmpeg sau bước unit test). CI chạy xanh lần đầu (bước 0.8).

### Added
- Bước Q.1: bộ đo chất lượng — `shortvid eval` chạy bộ ý tưởng cố định
  `configs/eval/ideas.toml` (mở rộng lên 10 ý tưởng) ở mức `script` (chỉ kịch bản) hoặc `full`
  (làm trọn video); `--limit`, `--repeat`, `--label`, `--list`, `--compare A [B]`. Mỗi lần chạy
  lưu ở `data/eval/<run>/` (job riêng, không lẫn Lịch sử): `report.json` (profile, model, commit
  git, số đo từng ý tưởng: đạt kiểm tra, lỗi/cảnh báo, % lệch độ dài, số cảnh, số lần viết, thời
  gian; mức full thêm độ dài video, thời gian từng bước, nhãn quyền) + phiếu chấm tay
  `scores.toml` (1–5). Cuối lần chạy tự so với lần trước cùng mức, ghi rõ chỉ số tốt lên/kém
  đi và từng ý tưởng. Logic trong `core/evaluation.py` (chỉ thư viện chuẩn). Hướng dẫn
  `docs/guides/quality-eval.md`.
- Bước 1.13: thư viện nhạc có giấy phép — người dùng chép nhạc vào `data/music-library/`
  (hoặc `SHORTVID_MUSIC_LIBRARY`), mỗi bài một phiếu `<bài>.license.toml`
  (`core/music_library.py`: đọc/kiểm tra phiếu, chọn bài theo tâm trạng cố định theo job;
  bài thiếu/sai phiếu không bao giờ được dùng). Provider `music-library-local`
  (`providers/music_library.py`: lặp bài ngắn, chuẩn hóa ~-21 LUFS, mờ dần). Nguồn nhạc chọn
  theo từng video: `--music-source synth|library` ở `music`/`video`/`make`, API
  (`source`, `music_source`, `GET /api/music?source=`), tab ⑤ (ô nguồn nhạc, danh sách bài +
  nhãn từng bài, nút "Đổi bài khác"). `shortvid music --library` và `--library-template`.
  Nhãn video tính theo phiếu của đúng bài (`music-track:<file>`), câu ghi công của phiếu hiện
  ở "Cần ghi công"; phiếu chưa có nguồn/ngày kiểm tra hoặc bài có Content ID → cảnh báo.
  `LicenseEntry.credit`. Hướng dẫn `docs/guides/music-library.md`; nghiên cứu nguồn nhạc ở
  `context/music-sources.md`. CLI in stderr bằng UTF-8.
- Bước 1.11: nhãn quyền sử dụng 🟢/🟡/🔴 cho từng video (SPEC §4) — `core/rights.py` (chỉ thư
  viện chuẩn): nhãn thấp nhất thắng; `unknown`/`test_only`/thiếu trong sổ → 🔴, `no` → 🟡,
  `conditional` → 🟢 có điều kiện (cảnh báo nếu chưa xác minh); điều kiện của phần mềm chạy trên
  máy (FFmpeg, ComfyUI…) không ràng buộc video. Mỗi lần ghép ghi `video/<chất lượng>.rights.json`
  (nhãn, lý do, mọi thành phần + giấy phép + giải thích tiếng Việt, ghi công, cảnh báo kênh kiếm
  tiền, gợi ý nhãn AI, "không phải tư vấn pháp lý"); video cũ được tính bù khi xem. `shortvid
  video` và `shortvid make` in nhãn; API trả `video_data[q].rights`; tab ⑤ và khung "Làm trọn
  video" hiện nhãn + lý do + danh sách thành phần. Sổ giấy phép thêm trường `test_only`
  (`fake-llm`, `fake-tts`) và `LicenseEntry.test_only`.
- Bước 1.10: kiểm thử end-to-end — profile `ci` (`test_only = true`) với provider giả
  `providers/fakes.py`: `fake-llm` (kịch bản tiếng Việt cố định, đúng độ dài, qua kiểm tra) và
  `fake-tts` (âm báo theo nhịp đọc tiếng Việt), cùng `align-estimate`, `image-placeholder`, nhạc
  tự tạo và FFmpeg thật. `tests/test_e2e.py` (`pytest -m e2e`, ~10 s): CLI ra MP4 đúng chuẩn,
  làm tiếp sau lỗi ghép, API nền. Sổ giấy phép thêm `align-estimate`, `image-placeholder`,
  `fake-llm`, `fake-tts` (hai mục giả: không thương mại). CI cài FFmpeg và chạy e2e.
- Bước 1.9: làm tiếp từ bước lỗi — `make_all(job_id=...)` bỏ qua bước đã xong và còn hợp lệ
  (`pipeline_done`), dùng lại tùy chọn lần trước (`saved_options`), bước bỏ qua ghi
  `skipped`, run có `started_at`; trạng thái job hết "failed" khi làm tiếp thành công.
  `shortvid make --resume <job>` (cờ mới ghi đè tùy chọn cũ; khi lỗi in sẵn lệnh làm tiếp);
  API `POST /api/jobs/{id}/make`; run "running" mà không có luồng chạy được báo `interrupted`;
  tab ① nút "▶ Làm tiếp", bấm job trong lịch sử mở bảng tiến độ, 🎬 cho job đã xong.
- Bước 1.8: làm trọn video bằng một lệnh — use case `make_all` + `MakeOptions` (kịch bản →
  giọng → phụ đề → ảnh từng cảnh → nhạc + ghép), tiến độ lưu ở `job["run"]` (trạng thái từng
  bước, cảnh đang làm, thời gian, cảnh báo, lỗi); `create_job`; `synthesize_job(on_scene=...)`.
  Lệnh `shortvid make "ý tưởng" [--template --seconds --llm --voice --images --quality
  --music]`; API `POST/GET /api/make` (chạy nền, một video một lúc, 409 nếu đang bận); tab ①
  nút "⚡ Làm trọn video" với bảng tiến độ, link sang tab từng bước, xem/tải video.
- Bước 1.7 (+ Q.10): nhạc nền — provider `music_synth` (`music-synth-builtin`): FFmpeg `aevalsrc`
  tự tạo hợp âm êm + tiếng gảy rải nốt, 4 tâm trạng (calm, uplifting, energetic, emotional, có
  tên gọi khác như sad/happy), không dùng bài hay mẫu thu âm nào → 🟢. Composer trộn nhạc dưới
  lời đọc với **ducking** (`sidechaincompress` theo giọng), fade vào/ra, `alimiter`.
  `core.composition.MusicMix`; use case `make_music` (dùng lại file nếu cùng tâm trạng và đủ
  dài, `none` = tắt nhạc, nhớ lựa chọn theo job); video bị đánh dấu cũ khi đổi nhạc. Lệnh
  `shortvid music --job [--mood] [--list]`, `shortvid video --music`; API
  `/api/jobs/{id}/music`, `/api/music`, `music` trong `/api/jobs/{id}/video`; tab ⑤ chọn tâm
  trạng + nghe thử nhạc. Roadmap thêm 1.13 (thư viện nhạc có giấy phép).
- Bước 1.6: ghép video — `core/composition.py` (cảnh theo dòng thời gian giọng đọc, Ken Burns
  luân phiên zoom/pan, chuyển cảnh không làm lệch tiếng), `subtitles.to_ass` (phụ đề karaoke:
  chữ đang đọc tô vàng, chữ sắp đọc hơi mờ), provider `composer_ffmpeg` (zoompan trên ảnh phóng
  2×, xfade, chỉnh màu eq, cháy chữ libass, H.264/AAC +faststart). Hai chất lượng: xem nhanh
  720×1280 và bản cuối 1080×1920. Lệnh `shortvid video --job [--quality]`, API
  `/api/jobs/{id}/video`, `/api/composer`; tab ⑤ Ghép video (bước còn thiếu kèm link, xem và tải
  .mp4, cảnh báo khi giọng/phụ đề/ảnh đổi sau khi ghép). Font Be Vietnam Pro (OFL) trong
  `assets/fonts/`.
- Bước 1.5: ảnh cho từng cảnh — `core/visuals.py` (khung 9:16 theo megapixel của model,
  ghép prompt + phong cách mẫu, seed ổn định theo job/cảnh), provider `image_comfyui`
  (FLUX.1 schnell fp8 và SDXL qua HTTP API của ComfyUI, workflow JSON trong
  `configs/workflows/`) và `image_placeholder` (ảnh nền màu, không cần model). Lệnh
  `shortvid images --job [--method] [--scene N] [--regenerate] [--force]` và `shortvid comfyui`;
  API `/api/jobs/{id}/images`, `/api/image`; tab ④ Ảnh (lưới ảnh 9:16, tạo lại từng cảnh, phóng
  to, trạng thái ComfyUI, nhãn quyền sử dụng). Lưu `images/scene_XX.png` + `images.json`; chạy
  lại chỉ tạo cảnh mới/đổi mô tả; ảnh tạm không ghi đè ảnh AI; đổi giọng không xóa ảnh.
- Profile `standard` dùng `flux1-schnell` (chủ dự án chọn); sổ giấy phép: `flux1-schnell`
  (đã đọc giấy phép), `t5-v1_1-xxl`, `clip-vit-l-14`, cập nhật `comfyui`; báo cáo quét
  Comfy-Org/ComfyUI. Thư mục `tools/` (git-ignored) cho runtime tự cài.
- Bước 1.4: phụ đề khớp giọng đọc — `core/subtitles.py` (căn chữ kịch bản với thời gian
  ASR, chia dòng ngắn không để từ cuối câu đứng một mình, xuất SRT), provider `asr_whisper`
  (faster-whisper small / large-v3-turbo, CPU int8, tự đọc audio bằng soundfile + soxr) và
  `asr_estimate` (không cần model). Lệnh `shortvid subtitles --job [--method]`, API
  `/api/jobs/{id}/subtitles`, `/api/asr`, tab ③ Phụ đề (karaoke, bấm dòng để tua, tải .srt).
  Lưu `subtitles.json`, `subtitles.srt`, `audio/full.wav`; audio mới làm phụ đề cũ bị đánh dấu.
  Nhóm phụ thuộc `asr-whisper`.
- Sổ giấy phép: `faster-whisper-small`, `faster-whisper-large-v3-turbo`, `ctranslate2`,
  `pyav-ffmpeg` (có điều kiện, xử lý ở 5.0), `shortvid-builtin`; báo cáo quét faster-whisper
  (2026-12-08) và CTranslate2.
- Bước 1.3: giọng đọc tiếng Việt VieNeu-TTS v3 Turbo (ONNX/CPU, 25 giọng có sẵn) —
  provider `tts_vieneu`, lệnh `shortvid tts` (đoạn chữ, `--job`, `--list-voices`), API
  `/api/tts/voices`, `/api/tts`, `/api/jobs/{id}/tts`, file audio qua `/media/`, tab ② Giọng đọc
  (nghe thử, đọc cả kịch bản, phát liên tục, nhãn quyền sử dụng). Audio từng cảnh lưu ở
  `data/jobs/<id>/audio/`; chạy lại chỉ tạo cảnh mới/sửa/đổi giọng.
- Thư mục model `models/` (`SHORTVID_MODELS_DIR`), cache Hugging Face đặt trong đó.
- Sổ giấy phép: `moss-audio-tokenizer-nano`, `sea-g2p`, `python-tts-stack` (soxr LGPL), trường
  `user_note` tiếng Việt hiển thị trên giao diện; báo cáo quét VieNeu v3 và sea-g2p.
- Bước 1.2: `core/script_check.py` kiểm tra kịch bản (độ dài so với mục tiêu ±25%, chữ ngoài
  ngôn ngữ đích, số cảnh, độ dài câu); AI tự viết lại tối đa 2 lần và giữ bản tốt nhất; giao
  diện + CLI hiện báo cáo kiểm tra. Ngưỡng cấu hình trong template (`max_words_per_sentence`,
  `length_tolerance`).
- Quy trình SDLC Agile lặp: `docs/PROCESS.md`, ADR-0006, tiêu chí nghiệm thu SPEC §8, skill
  `/release`, `/next-step` đi đủ vòng (yêu cầu → … → demo), mẫu PR và issue trong `.github/`.
- Test tích hợp với model thật (`pytest -m integration`, tự bỏ qua khi thiếu model);
  bộ ý tưởng mẫu `configs/eval/ideas.toml`.
- Bước 1.1: provider Ollama (`qwen3-4b/8b/14b`) viết kịch bản JSON theo schema từ ý tưởng +
  mẫu nội dung; lệnh `shortvid script "ý tưởng"`.
- Phòng thử nghiệm web: `shortvid serve` (FastAPI, nhóm phụ thuộc `api`), tab ① Kịch bản,
  API `/api/health`, `/api/options`, `/api/script`, `/api/jobs`.
- Lưu job vào thư mục dữ liệu (`core/storage.py`): `data/jobs/<job_id>/job.json` +
  `script.json`; đổi chỗ bằng `SHORTVID_DATA_DIR`. ADR-0005.
- Mục `python-api-stack` trong sổ giấy phép; `.claude/launch.json` cho phòng thử nghiệm.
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

### Changed
- Profile có `test_only`: `license-check --mode commercial` (mọi profile) bỏ qua profile chỉ
  để thử; model giả không hiện trong danh sách chọn model của profile khác.
- Video bị đánh dấu cũ khi audio của bất kỳ cảnh nào đổi (trước chỉ so với `full.wav`, file
  này chỉ được ghép lại ở bước phụ đề).
- `storage.write_json` thử lại khi Windows khóa `job.json` (API đọc trong lúc pipeline ghi).
- Interface `MusicSource`: `moods()`, `check()`, `pick(mood, min_duration_s, out_path)`;
  `Composer.compose(..., music: MusicMix | None)` thay cho `music_path`. Profile dùng
  `music-synth-builtin`; template `[music] volume_db` giờ là mức nhạc trước ducking (-4/-6 dB).
- Interface `Composer`: `check()` + `compose(shots, audio_path, out_path, settings,
  subtitles_ass, fonts_dir, music_path)` thay cho bản dùng `Script` (chưa có adapter cũ).
- `.claude/launch.json`: playground chạy `uv run --no-sync` để không đụng `shortvid.exe` khi
  ComfyUI đang chạy.
- Ghim `vieneu==3.8.7` (bước 1.12) và lưu bản chụp model card VieNeu v3 Turbo (revision
  `b5daee7`, có sha256) ở `docs/legal/model-cards/`; sổ giấy phép bỏ yêu cầu xin xác nhận
  bằng văn bản (quyết định của chủ dự án). Roadmap: phần Nâng chất lượng Q.1–Q.10, 4.6 thành
  tùy chọn, 4.7–4.10 là tính năng tạo giọng tùy chọn cho người dùng.
- Interface `ImageGenerator`: `check()` + `generate(prompt, out_path, width, height,
  negative, seed)` thay cho `generate(scene, …)` (chưa có adapter nào dùng bản cũ).
- Profile lite/standard/pro dùng TTS `vieneu-tts-v3-turbo` thay cho giọng Piper chưa rõ giấy phép.
- `SpeechSynthesizer` có `list_voices()` và tham số `voice`; thêm `VoiceInfo`.
- Tốc độ đọc tiếng Việt ước tính 3,8 từ/giây (đo thật trên VieNeu); vòng tự sửa kịch bản giữ bản
  gần độ dài mục tiêu nhất khi số lỗi bằng nhau, và báo model số từ cần cho từng cảnh.
- `ScriptWriter` có thêm `revise_script(...)`; lỗi JSON từ model là `ScriptFormatError`.
- Ước tính tốc độ đọc tiếng Việt 3 từ/giây (trước là 2,5).
