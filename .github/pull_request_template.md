## Mục đích

<!-- Bước roadmap nào? (vd. 1.3) Làm gì, vì sao? -->

## Thay đổi chính

-

## Definition of Done (docs/PROCESS.md §3)

- [ ] Đạt tiêu chí nghiệm thu trong SPEC §8
- [ ] `ruff check` + `ruff format --check` sạch
- [ ] `pytest` xanh, có test cho code mới
- [ ] `pytest -m integration` đã chạy (hoặc ghi lý do bỏ qua)
- [ ] `shortvid license-check` không có ERROR; thành phần mới có trong sổ giấy phép / báo cáo `/vet-repo`
- [ ] Đã thử trên CLI và phòng thử nghiệm
- [ ] Đã cập nhật ROADMAP, CHANGELOG, MAP.md, ADR (nếu cần)
- [ ] Không có secret, model, dữ liệu người dùng trong diff

## Cách thử

```
cd backend
uv run shortvid serve
```
