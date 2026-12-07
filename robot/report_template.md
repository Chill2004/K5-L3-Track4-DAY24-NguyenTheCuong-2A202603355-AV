# Báo cáo Day 24 · Robot

- Họ tên, MSSV, phiên bản Python, commit chạy và commit trước reveal
- Tổng hợp verifier và đường dẫn JSON/CSV

## A · Offset thời gian

- Dự đoán, dấu thời gian, cơ chế và điều kiện.
- Bảng cấu hình × split × metric kèm đơn vị. Nêu tiêu chí chọn trên tuning và kết quả eval.
- Một phép tính v·Δt, ω·Δt·r và liên hệ với đoạn quay. Đối chiếu dự đoán.

## B · Quỹ đạo và quyết định

- Dự đoán ban đầu. Bảng theo mô hình, horizon và kiểu chuyển động.
- So CV với hai mô hình còn lại và với bài đọc về người đi bộ. Lập bảng hai luật × hai mức C, đếm dừng sót/thừa và mẫu thiếu track. Báo độ phủ một phía 3σ theo nhóm với số mẫu và đối chiếu 99,87 %. Phân tích rủi ro của từng luật.
- Ghi split, metric, đơn vị và cơ chế giải thích.

## C · Chẩn đoán

- Dự đoán ban đầu. Dẫn commit chẩn đoán trước reveal, thời điểm hai bước và bảng đối chiếu trên eval.
- So độ trễ và báo giả giữa NIS cửa sổ và CUSUM. Ghi lượng lượt không phát hiện.
- Nêu điều dự đoán đúng hoặc sai dựa trên dữ liệu.

## Giới hạn và tái lập

- Các giới hạn, kèm điều kiện áp dụng kết luận.
- Lệnh chạy lại, kết quả verifier và bằng chứng bonus nếu có.
