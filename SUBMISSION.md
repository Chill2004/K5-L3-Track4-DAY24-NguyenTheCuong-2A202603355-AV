# Nộp bài Day 24 · K5 L3–L4 · Track 4

Bài nộp cá nhân. Chọn AV hoặc Robot làm nhánh chính để đặt tên fork, chạy bộ kiểm và nộp báo cáo. Mỗi học viên tự nộp URL fork Public của mình. [Cách fork và clone](README.md#bắt-đầu).

Nếu hoàn thành cả hai nhánh, đặt tên fork theo nhánh chính, giữ nhánh phụ trong cùng fork, chạy `python verify.py --mssv MSSV --rerun` trong thư mục của cả hai nhánh và thêm mục `# Nhánh phụ` vào cuối cùng tệp báo cáo. Nộp một URL fork như bình thường để nhận [điểm cộng](RUBRIC.md#điểm-cộng-khi-hoàn-thành-cả-hai-nhánh).

## Tên repo

- Nhánh chính AV dùng `K5-<Level>-Track4-DAY24-HoVaTen-MSSV-AV`.
- Nhánh chính Robot dùng `K5-<Level>-Track4-DAY24-HoVaTen-MSSV-ROBOT`.

Chọn `L3` hoặc `L4` theo lớp. Viết họ tên liền, không dấu. Ví dụ `K5-L3-Track4-DAY24-NguyenVanAn-20241234-AV`.

## Tệp nộp và bước kiểm

- Giữ lời giải, `results.json`, `results/A.csv`, `results/B.csv`, `results/C.csv` và `results/runs.csv` trong thư mục nhánh. [AV](src/av/SUBMISSION.md) · [Robot](src/robot/SUBMISSION.md).
- Đặt báo cáo tại `report/individual/<MSSV>_<HoTen>.md`. Dùng đúng MSSV đã truyền vào `--mssv`. [Chọn mẫu báo cáo](report/individual/README.md).
- Giữ commit chẩn đoán trước `reveal` trong lịch sử nhánh nộp. Từ thư mục nhánh, chạy `python verify.py --mssv MSSV --rerun`. Verifier kiểm commit ghi trong `runs.csv`. Xem [rubric](RUBRIC.md) cho các mục Coach đối chiếu riêng.
- Xử lý dòng `FAIL` trước khi nộp. Với `WARN` về hiệu năng, giữ kết quả máy sinh và giải thích trong báo cáo. Verifier vẫn kiểm tái lập khi hồ sơ hợp lệ.

## Cập nhật fork từ bố cục cũ

Dùng các bước này nếu fork có thư mục `av/` hoặc `robot/` ngay ở gốc repo. Nếu một lần gộp trước đang dừng vì xung đột, lưu riêng mọi chỉnh sửa đã làm khi xử lý xung đột, rồi chạy `git merge --abort` trước khi thử lại.

1. Từ gốc fork, commit lời giải, báo cáo và các tệp kết quả đã có. Chạy `git status --short` để kiểm tra thư mục làm việc đã sạch.
2. Sau khi bản mới có trên `main` của repo Học viên, chạy từng lệnh sau từ gốc fork. Chạy lệnh gộp sau khi lệnh tải bản mới thành công.

   ```bash
   git fetch https://github.com/VinUni-AI20k/K5-L3L4-Track4-Day24-Sensor-Fusion-Prediction.git main
   git -c merge.directoryRenames=true merge --no-edit FETCH_HEAD
   ```

   Tùy chọn này cho Git chuyển các tệp đã commit theo thư mục được đổi tên. Nếu Git vẫn báo xung đột, gửi `git status --short` cho Coach để được hỗ trợ.

3. Kiểm tra lời giải và các tệp kết quả nằm trong `src/av/` hoặc `src/robot/` theo nhánh đã chọn. Nếu báo cáo cũ được chuyển thành `src/av/report.md` hoặc `src/robot/report.md`, chuyển tệp đó vào `report/individual/<MSSV>_<HoTen>.md` bằng MSSV và họ tên của bạn. Commit việc chuyển báo cáo.
4. Nếu đã chạy `reveal` ở bố cục cũ, giữ nguyên `runs.csv` và commit chẩn đoán trong lịch sử nhánh nộp. Verifier đọc lời giải và chẩn đoán ở đường dẫn cũ trong commit đó. Nếu chưa chạy `reveal`, thực hiện [các bước chốt kết quả](CHECKPOINTS.md#chốt-kết-quả-trước-khi-reveal) từ bố cục mới. Sau đó quay lại [tệp nộp và bước kiểm](#tệp-nộp-và-bước-kiểm).

## Gửi link

1. Commit phần kết quả sau reveal và báo cáo. Chạy `git push origin HEAD`.
2. Mở URL gốc của fork trong cửa sổ ẩn danh. Giữ nhánh GitHub tự mở và kiểm tra thấy commit cuối, báo cáo cá nhân và các tệp kết quả của nhánh lab đã chọn. Nếu bài nằm trên một nhánh Git khác, gộp nhánh đó vào nhánh mặc định của fork, giữ lịch sử commit chẩn đoán, rồi kiểm tra lại URL gốc.
3. Nộp URL gốc của fork đã kiểm tra vào mục Day 24 Track 4 trên LMS theo thông báo của Key Coach.

**Hạn mặc định 23:59 ngày 10/12/2026 (UTC+7)**, trừ khi Key Coach thông báo mốc khác.
