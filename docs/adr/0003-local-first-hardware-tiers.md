# ADR-0003: Ưu tiên chạy local, phân tier theo phần cứng, giấy phép là cổng bắt buộc

- Trạng thái: Accepted
- Ngày: 2026-12-08

## Bối cảnh

Bản đầu cần tiết kiệm chi phí và thấy kết quả nhanh; sản phẩm phải chạy trên máy yếu lẫn mạnh
và có thể thương mại hóa hợp pháp.

## Quyết định

1. v0.x chạy **local-first**; provider cloud thêm ở Phase 5 qua cùng interface.
2. Bốn tier: `lite`, `standard`, `pro`, `cloud`. Lệnh `doctor` gợi ý tier từ VRAM.
3. **Sổ đăng ký giấy phép** (`registry/licenses.toml`) là nguồn sự thật duy nhất;
   `license-check --mode commercial` chặn thành phần cấm/không rõ giấy phép.
4. Model **không nhúng vào bộ cài**; tải từ nguồn chính thức khi người dùng cần.
5. Phát triển dùng Python 3.12 (tương thích PyTorch/CUDA); core giữ tương thích ≥ 3.12.

## Hệ quả

- Chất lượng bản local bị giới hạn bởi model có giấy phép thương mại (đặc biệt TTS tiếng Việt).
- Khi chưa có lựa chọn local hợp lệ, chế độ `dev` vẫn chạy được để thử nghiệm, nhưng không
  phát hành thương mại được cho đến khi thay thế.
