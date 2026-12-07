# Nộp bài Day 24 · K5 L3–L4 · Track 4

Bài nộp cá nhân. Mỗi học viên tự nộp URL fork Public cho một nhánh AV hoặc Robot. [Cách fork và clone](README.md#bắt-đầu).

## Tên repo

- AV dùng `K5-<Level>-Track4-DAY24-HoVaTen-MSSV-AV`.
- Robot dùng `K5-<Level>-Track4-DAY24-HoVaTen-MSSV-ROBOT`.

Chọn `L3` hoặc `L4` theo lớp. Viết họ tên liền, không dấu. Ví dụ `K5-L3-Track4-DAY24-NguyenVanAn-20241234-AV`.

## Tệp nộp và bước kiểm

- Giữ lời giải, `results.json`, `results/A.csv`, `results/B.csv`, `results/C.csv` và `results/runs.csv` trong thư mục nhánh. [AV](src/av/SUBMISSION.md) · [Robot](src/robot/SUBMISSION.md).
- Đặt báo cáo tại `report/individual/<MSSV>_<HoTen>.md`. Dùng đúng MSSV đã truyền vào `--mssv`. [Chọn mẫu báo cáo](report/individual/README.md).
- Giữ commit chẩn đoán trước `reveal` trong lịch sử nhánh nộp. Từ thư mục nhánh, chạy `python verify.py --mssv MSSV --rerun`. Verifier kiểm commit ghi trong `runs.csv`. Xem [rubric](RUBRIC.md) cho các mục Coach đối chiếu riêng.
- Xử lý dòng `FAIL` trước khi nộp. Với `WARN` về hiệu năng, giữ kết quả máy sinh và giải thích trong báo cáo. Verifier vẫn kiểm tái lập khi hồ sơ hợp lệ.
- Nếu đã bắt đầu từ bố cục cũ, cập nhật fork rồi chuyển lời giải và các tệp kết quả vào nhánh tương ứng dưới `src/`. Chuyển báo cáo sang `report/individual/` và đổi tên theo mẫu. Nếu đã chạy `reveal`, giữ nguyên `runs.csv` và commit chẩn đoán trong lịch sử nhánh nộp. Verifier đọc lời giải và chẩn đoán ở đường dẫn cũ trong commit đó. Nếu chưa chạy `reveal`, thực hiện [các bước chốt kết quả](CHECKPOINTS.md#chốt-kết-quả-trước-khi-reveal) từ bố cục mới.

## Gửi link

1. Commit phần kết quả sau reveal và báo cáo. Chạy `git push origin HEAD`.
2. Mở URL gốc của fork trong cửa sổ ẩn danh. Giữ nhánh GitHub tự mở và kiểm tra thấy commit cuối, báo cáo cá nhân và các tệp kết quả của nhánh lab đã chọn. Nếu bài nằm trên một nhánh Git khác, gộp nhánh đó vào nhánh mặc định của fork, giữ lịch sử commit chẩn đoán, rồi kiểm tra lại URL gốc.
3. Nộp URL gốc của fork đã kiểm tra vào mục Day 24 Track 4 trên LMS theo thông báo của Key Coach.

**Hạn mặc định 23:59 ngày 10/12/2026 (UTC+7)**, trừ khi Key Coach thông báo mốc khác.
