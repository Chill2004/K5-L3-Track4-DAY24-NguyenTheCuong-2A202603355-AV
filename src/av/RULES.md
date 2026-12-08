# Quy tắc nhánh AV

Áp dụng [quy tắc chung](../../RULES.md). Chỉ sửa các khối trong [av_lab/solution.py](av_lab/solution.py) và viết báo cáo. Nếu được cấp quyền làm bonus Data-VF, đặt script bonus trong `extras/`. Giữ nguyên mọi tệp kết quả do CLI sinh.

- Hoàn tất A trước B và C vì hai thí nghiệm này dùng lag chọn từ A.
- Dự đoán theo mã A/B/C và lưu trước lần chạy đó. Đối chiếu trong báo cáo bằng metric, đơn vị và điều kiện.
- Chạy C trước diagnose. Lưu mốc diagnose bằng commit trước reveal. Sau reveal, dùng nhãn để đối chiếu với chẩn đoán đã lưu.
- Cấu hình cuối dựa trên tuning. Không dùng nhãn eval để thay lựa chọn.
