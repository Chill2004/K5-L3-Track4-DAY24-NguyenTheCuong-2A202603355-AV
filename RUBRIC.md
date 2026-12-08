# Rubric · Day 24

| Nhánh | Điểm cơ bản | Chi tiết |
|---|---:|---|
| AV | 100 | 35 hiệu quả, 20 dự đoán, 20 phân tích, 15 bảo vệ miệng, 10 tái lập. [Rubric AV](src/av/RUBRIC.md) |
| Robot | 100 | 30 TODO, 15 thí nghiệm, 15 tái lập, 40 báo cáo. [Rubric Robot](src/robot/RUBRIC.md) |

Mỗi nhánh có tối đa 10 điểm bonus. Verifier dùng `FAIL` cho lỗi hiện vật, test hoặc tái lập và `WARN` cho chỉ số chưa đạt ngưỡng. Coach dùng rubric của nhánh để tính điểm ngưỡng và bài phân tích. Coach đối chiếu nội dung báo cáo, tệp được khóa, commit chẩn đoán trước reveal và phần bảo vệ nếu có. Áp dụng [trần 60 điểm](RULES.md) theo các vi phạm ghi trong quy tắc chung.

## Điểm cộng khi hoàn thành cả hai nhánh

Coach chấm nhánh chính theo rubric của nhánh đó, tối đa 100 điểm kể cả bonus trong nhánh. Nhánh còn lại (nhánh phụ) cho tối đa **10 điểm cộng**.

**Điểm cuối = min(100, điểm nhánh chính + điểm cộng).**

Chỉ xét điểm cộng khi bộ kiểm của nhánh chính không còn `FAIL`. Nhánh phụ phải nằm trong cùng fork, dùng cùng MSSV và cùng tệp báo cáo. Không tạo fork thứ hai.

| Mục | Điểm | Đạt khi | Bằng chứng |
|---|---:|---|---|
| Nhánh phụ chạy đúng | 5 | `python verify.py --mssv MSSV --rerun` trong `src/<nhánh phụ>/` không còn `FAIL`. Cho phép `WARN`. Có một `FAIL` bất kỳ thì mục này được 0. | đầu ra `verify.py` của nhánh phụ |
| Báo cáo nhánh phụ | 3 | Mục `# Nhánh phụ` ở cuối báo cáo điền đủ các phần của mẫu nhánh phụ. Số trích khớp tệp kết quả của nhánh đó. | báo cáo, kết quả nhánh phụ |
| So sánh hai nhánh | 2 | Một đoạn ngắn so sánh cách sai lệch thời gian giữa cảm biến (lag ở AV, offset ở Robot) ảnh hưởng tới quỹ đạo dự đoán. Trích ít nhất một số từ mỗi nhánh và ghi điều kiện so sánh. | báo cáo |

- Không tính bonus trong nhánh phụ (ví dụ phần Data-VF).
- [Quy tắc chung](RULES.md) áp dụng cho cả nhánh phụ. Vi phạm ở nhánh nào cũng áp trần 60 cho toàn bài và không cộng điểm cộng.
- Coach có thể hỏi về code nhánh phụ. Học viên không giải thích được thì mục "Nhánh phụ chạy đúng" được 0.
