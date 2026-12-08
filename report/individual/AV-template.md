# Báo cáo Day 24 · AV

- Họ tên, MSSV, phiên bản Python, commit chạy và commit trước reveal
- Tổng hợp verifier và đường dẫn JSON/CSV

## A · Lag và độ tươi

- Dự đoán, dấu thời gian, cơ chế và điều kiện.
- Bảng cấu hình × split × metric kèm đơn vị. Nêu tiêu chí chọn trên tuning và kết quả eval.
- Một phép tính v·Δt và liên hệ với số đo bị bỏ. Đối chiếu dự đoán.

## B · Quỹ đạo và quyết định

- Dự đoán ban đầu. Bảng ADE tổng hợp và FDE theo mốc cho ba mô hình. Bảng chi phí cảnh báo của đa mode theo p* trên tuning.
- Đối chiếu ADE/FDE, miss, minFDE và brier-minFDE với chi phí cảnh báo. So p* chọn trên tuning với 0,2. Bàn về độ hiệu chỉnh xác suất và điều kiện cảnh báo đúng.
- Ghi split, metric, đơn vị và cơ chế giải thích.

## C · Chẩn đoán

- Dự đoán ban đầu. Dẫn commit chẩn đoán trước reveal, thời điểm hai bước và bảng đối chiếu trên eval.
- Lọc hàng eval trong `results/C.csv`. So `pre_nis_mean` với `nis_mean` và `pre_mota` với `mota`. Dùng `diagnosis`, `correct` và `onset_error` để ghi nhận lỗi đoán sai hoặc sai thời điểm. Nêu giới hạn của cách xử lý dropout.
- Nêu điều dự đoán đúng hoặc sai dựa trên dữ liệu.

## Giới hạn và tái lập

- Ba giới hạn, kèm điều kiện áp dụng kết luận, gồm nhiễu radar mô phỏng so với thực tế.
- Lệnh chạy lại, kết quả verifier và bằng chứng bonus nếu có.
