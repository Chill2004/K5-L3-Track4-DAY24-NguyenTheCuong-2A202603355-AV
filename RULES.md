# Quy tắc chung · Day 24

- Làm cá nhân. Chọn [AV](src/av/README.md) hoặc [Robot](src/robot/README.md) làm nhánh chính. Làm thêm nhánh còn lại được [cộng điểm](RUBRIC.md#điểm-cộng-khi-hoàn-thành-cả-hai-nhánh). Dùng cùng MSSV cho mọi lệnh ở cả hai nhánh.
- Chỉ viết phần thân giữa các mốc TODO và BONUS trong solution.py. Giữ nguyên chữ ký hàm, test, verifier, runner, scaffold, mô phỏng, mã chấm thí nghiệm và `src/day24_io.py`.
- Mỗi dự đoán A, B, C có ít nhất 40 ký tự. Ghi trước lần chạy tương ứng, nêu cơ chế, metric và điều kiện. Khi bàn luận kết quả, đối chiếu lại dự đoán ban đầu.
- Chọn cấu hình trên tuning. Dùng eval để báo kết quả khi cấu hình đã cố định. Giữ toàn bộ dấu vết chạy do CLI sinh ra, kể cả các lượt lỗi.
- Chạy `diagnose`, lưu dấu vết và commit chẩn đoán, rồi mới `reveal`. Giữ nguyên code chẩn đoán đã dùng để chạy reveal. Ground truth eval chỉ dùng để đối chiếu sau bước này.
- Trích số đo thực nghiệm từ đầu ra có thể tái lập. Ghi đơn vị, cách tổng hợp, cấu hình và split. Với phép tính minh họa, ghi công thức và các giả định. Giữ nguyên CSV và JSON máy sinh.
- Lưu dữ liệu Data-VF-lab24 bên ngoài repo. Dữ liệu chỉ phục vụ buổi lab trong chương trình. Báo cáo bonus chỉ dùng số liệu và mô tả. Không đưa ảnh, dữ liệu gốc hay thông tin đăng nhập vào bài nộp.

Điểm tối đa 60 khi số liệu không khớp bản chạy lại, chọn tham số trên eval, ghi chẩn đoán sau reveal, hoặc sửa file chấm và file mô phỏng được khóa. Xem rubric của nhánh để biết các mục điểm và cách nộp.

## Dùng AI và trao đổi

Làm theo phạm vi Key Coach công bố cho Day 24. Ghi cách bạn dùng AI trong báo cáo nếu có. Bạn chịu trách nhiệm giải thích lời giải và kết quả của mình.

## Hạn nộp và dữ liệu

Xem [hạn và kênh nộp](SUBMISSION.md). Áp dụng quy định của lớp khi nộp muộn hoặc cập nhật sau hạn. Khi Key Coach đã cấp quyền dùng Data-VF, script bonus có thể đặt trong thư mục `extras/` của nhánh. Giữ dữ liệu và thông tin đăng nhập bên ngoài fork.
