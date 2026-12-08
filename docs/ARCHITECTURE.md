# Kiến trúc hệ thống

## 1. Tổng quan

```
┌──────────────┐   HTTP/WS   ┌──────────────────────────────────────────────┐
│  Frontend    │ ──────────► │  Backend (Python)                            │
│  React/Tauri │             │  API ─► Job Queue ─► Pipeline ─► Providers   │
└──────────────┘             │                         │                    │
                             │        Config (profiles, templates)          │
                             │        License Registry (gate)               │
                             └──────────────────────────────────────────────┘
```

Backend là trung tâm. Frontend chỉ là một client; CLI cũng là một client. Mọi tính năng
phải dùng được từ CLI trước, rồi mới lên giao diện.

## 2. Các lớp (từ trong ra ngoài)

| Lớp | Thư mục | Quy tắc |
|---|---|---|
| **Core** | `backend/src/shortvid/core/` | Chỉ dùng thư viện chuẩn Python. Không import provider, không import framework web. |
| **Providers** | `backend/src/shortvid/providers/` | Mỗi model/dịch vụ là một adapter cài đặt interface của core. Được phép dùng thư viện ngoài. |
| **Stages** | `backend/src/shortvid/stages/` *(Phase 1)* | Mỗi bước pipeline gọi provider qua interface. |
| **API** | `backend/src/shortvid/api/` *(Phase 2)* | FastAPI, chỉ điều phối, không chứa logic nghiệp vụ. |
| **Frontend** | `frontend/` *(Phase 3)* | Giao tiếp với backend qua API có version. |

Phụ thuộc chỉ đi **từ ngoài vào trong**: API → Stages → Core ← Providers.

## 3. Pipeline

```
VideoRequest(idea, template, language, ...)
  → script    (LLM)        : Script{title, scenes[narration, visual_prompt]}
  → voice     (TTS)        : audio từng cảnh + thời lượng
  → visuals   (Image/Video): hình/clip từng cảnh
  → subtitles (ASR)        : cue phụ đề khớp từng từ
  → music     (Library)    : nhạc nền có giấy phép
  → compose   (FFmpeg)     : MP4 9:16
```

- Mỗi stage đọc/ghi vào `JobContext`, lưu kết quả trung gian vào thư mục job để **resume** được.
- Giọng đọc quyết định nhịp video: thời lượng cảnh = thời lượng audio của cảnh đó.

## 4. Providers & khả năng thay model

- Mỗi provider khai báo `ProviderInfo` (kind, id, license_id, yêu cầu VRAM...).
- `ProviderRegistry` tìm provider theo `kind` + `id` trong profile.
- Đổi model = đổi một dòng trong `configs/profiles/*.toml`. Không sửa code.

## 5. Tier phần cứng

| Tier | Điều kiện | Chiến lược hình ảnh |
|---|---|---|
| lite | Không có GPU rời / VRAM < 7.5GB | Ảnh kho (stock) + hiệu ứng chuyển động |
| standard | VRAM ≥ 7.5GB | Sinh ảnh AI (FLUX.1 schnell fp8 qua ComfyUI; SDXL dự phòng) |
| pro | VRAM ≥ 16GB | Sinh ảnh tốt hơn + clip video AI |
| cloud | Bất kỳ | Gọi API trả phí *(Phase 5)* |

Lệnh `shortvid doctor` phát hiện phần cứng và gợi ý tier.

## 6. Giấy phép là một "cổng" (gate)

- Mọi model, runtime, font, nguồn nhạc/ảnh phải có mục trong `registry/licenses.toml`.
- Chế độ `commercial`: chặn mục có `commercial = "no"` hoặc `"unknown"`, cảnh báo mục
  `"conditional"` chưa được xác minh (`verified = false`).
- Chi tiết: [legal/LICENSE_POLICY.md](legal/LICENSE_POLICY.md).

## 7. Nội dung đa lĩnh vực

`configs/templates/*.toml` = gói nội dung: giọng văn, cấu trúc kịch bản, phong cách hình,
độ dài mục tiêu. Thêm lĩnh vực mới = thêm file, không sửa code.

## 8. Quyết định kiến trúc

Xem [adr/](adr/). Mọi quyết định lớn phải có ADR.
