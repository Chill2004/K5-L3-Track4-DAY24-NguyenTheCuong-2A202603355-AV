# Rubric · Robot · 100 điểm

| Hạng mục | Điểm | Cách chấm |
|---|---:|---|
| TODO | 30 | TODO 1–7 lần lượt 4, 5, 4, 5, 4, 4, 4 điểm. |
| Thí nghiệm | 15 | A/B/C mỗi mục 5 điểm khi chạy đủ, chọn trên tuning và báo trên eval. |
| Tái lập | 15 | Verifier chạy lại (8), nhật ký (4), repo sạch (3). |
| Báo cáo | 40 | Dự đoán A/B/C (9), phép tính TN A (8), nhận định về CV trong TN B (10), so trễ phát hiện TN C (7), metric và điều kiện (4), giới hạn (2). |

## Ngưỡng trong verifier

- ATE ≤ 0,093 m
- NEES trong dải ≥ 0,211
- NIS trong dải ≥ 0,743
- FDE ≤ 2,248 m
- HOTA ≥ 0,204
- IDF1 ≥ 0,207
- Độ đúng chẩn đoán ≥ 0,400
- Trễ phát hiện ≤ 19,477 s
- Báo giả ≤ 4,006 lần/phút

Các ngưỡng dùng để tự kiểm kết quả tổng hợp và hiện dưới dạng `WARN` khi chưa đạt. Verifier lấy sai số, trễ và báo giả cao nhất trên eval, lấy các tỷ lệ nhất quán và tracking thấp nhất, rồi tính độ đúng chẩn đoán trên toàn bộ seed eval. Điểm tái lập dựa trên khả năng chạy lại và chứng cứ quy trình. Điểm báo cáo cần cả số liệu và lập luận.

## Bonus

`ci_heading` (+3), `retrodict` (+3), `cusum_delay` (+3). Trình bày có bằng chứng (+2), gồm lựa chọn [bonus Data-VF-lab24](../../README.md#bonus-dữ-liệu-thật-tuỳ-chọn-data-vf-lab24) nếu làm. Tổng bonus tối đa +10.

Áp dụng [trần 60](../../RULES.md) khi vi phạm quy trình.
