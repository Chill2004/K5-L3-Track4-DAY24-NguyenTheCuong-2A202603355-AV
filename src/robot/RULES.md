# Quy tắc nhánh Robot

Áp dụng [quy tắc chung](../../RULES.md). Chỉ sửa các khối trong [robot_lab/solution.py](robot_lab/solution.py) và viết báo cáo. Nếu được cấp quyền làm bonus Data-VF, đặt script bonus trong `extras/`. Giữ nguyên mọi tệp kết quả do CLI sinh.

- Khi phân tích luật dừng, lấy cả hai mức C từ kết quả B đã tạo và ghi cách xử lý mẫu thiếu track.
- Dự đoán theo mã A/B/C và lưu trước lần chạy đó. Đối chiếu trong báo cáo bằng metric, đơn vị và điều kiện.
- Chạy C trước diagnose. Lưu mốc diagnose bằng commit trước reveal. Sau reveal, dùng nhãn để đối chiếu với chẩn đoán đã lưu.
- Cấu hình cuối dựa trên tuning. Không dùng nhãn eval để thay lựa chọn.
