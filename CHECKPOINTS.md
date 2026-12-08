# Checkpoint · Day 24

Bài cá nhân, thời lượng 3 giờ. Chọn [checkpoint AV](src/av/CHECKPOINTS.md) hoặc [checkpoint Robot](src/robot/CHECKPOINTS.md) để xem việc cần làm, đầu ra và cách tự kiểm ở mỗi mốc.

## Chốt kết quả trước khi reveal

1. Hoàn tất các TODO và bonus mã nguồn bạn định nộp. Giữ dự đoán A, B, C đã ghi từ trước.
2. Trong thư mục nhánh, chạy `python run_lab.py all --mssv MSSV` (AV) hoặc `python run_all.py all --mssv MSSV` (Robot). Lệnh tạo lại A, B, C và ghi chẩn đoán với cùng phiên bản `solution.py`.
3. Commit lời giải, JSON, CSV và nhật ký. Kiểm tra `git commit` đã thành công rồi chạy `reveal`. Lệnh này kiểm commit hiện tại có đúng lời giải và chẩn đoán trong `results.json` trước khi mở nhãn.
4. Tạo [báo cáo cá nhân](report/individual/README.md), chạy `python verify.py --mssv MSSV --rerun` và hoàn tất [nộp bài](SUBMISSION.md).

Cả lượt `all` và `--rerun` đều chạy mô phỏng A–C. Chuẩn bị báo cáo từ các kết quả ở checkpoint, sau đó cập nhật số liệu sau reveal. Nếu chưa kịp chạy xong trong buổi, hoàn tất trước hạn nộp.

Mỗi thư mục nhánh chỉ chạy một lệnh thí nghiệm hoặc verifier tại một thời điểm. Nếu gặp lỗi ghi tệp, khắc phục nguyên nhân rồi chạy lại đúng lệnh vừa lỗi. Giữ các dòng lỗi trong `runs.csv`. Số lượt trong kết quả đếm các lần ghi đầu ra thành công.
