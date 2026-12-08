# ADR-0006: Áp dụng SDLC theo mô hình Agile lặp và tăng dần

- Trạng thái: Accepted (chủ dự án duyệt 2026-12-08)
- Ngày: 2026-12-08

## Bối cảnh

Chủ dự án muốn dự án đi theo một vòng đời phát triển phần mềm (SDLC) rõ ràng. Rà soát cho thấy
nửa đầu vòng đời đã có: kế hoạch (ROADMAP), yêu cầu (SPEC), thiết kế (ARCHITECTURE, ADR) và
quy tắc code. Nửa sau còn mỏng: chưa có tiêu chí nghiệm thu, chưa có kế hoạch kiểm thử nhiều
tầng, chưa có quy trình phát hành và vận hành.

## Các phương án

1. **Waterfall:** làm xong hết yêu cầu, rồi thiết kế, rồi code. Không hợp: model AI thay đổi
   liên tục, và chủ dự án muốn thử được sản phẩm sau từng bước nhỏ.
2. **Scrum đầy đủ:** sprint cố định, họp hằng ngày, nhiều vai trò. Quá nặng cho một người làm.
3. **Agile lặp và tăng dần, nhẹ:** mỗi bước roadmap là một vòng SDLC thu nhỏ, có Definition of
   Done; phát hành theo Phase.

## Quyết định

Chọn phương án 3. Chi tiết trong [docs/PROCESS.md](../PROCESS.md):

- Mỗi bước roadmap đi đủ các giai đoạn: yêu cầu (tiêu chí nghiệm thu trong SPEC §8), thiết kế,
  code, kiểm thử, review, demo trên phòng thử nghiệm, rồi ghi lại.
- Definition of Done chung cho mọi bước.
- Kiểm thử 4 tầng: unit (CI), tích hợp (model thật, marker `integration`), end-to-end, chất
  lượng (bộ ý tưởng mẫu).
- Phát hành theo SemVer, mỗi Phase là một bản MINOR, qua skill `/release`.
- Vận hành: GitHub Issues có mẫu, mức ưu tiên P0–P2, quét giấy phép định kỳ.

## Hệ quả

- Mỗi bước tốn thêm chút công để viết tiêu chí nghiệm thu và review, đổi lại ít làm lại hơn.
- Skill `/next-step` được nâng cấp để tự đi đủ vòng; thêm skill `/release`.
- Khi có thêm người hoặc lên production, có thể chuyển sang Scrum hoặc Kanban mà không phải
  đổi tài liệu nền.
