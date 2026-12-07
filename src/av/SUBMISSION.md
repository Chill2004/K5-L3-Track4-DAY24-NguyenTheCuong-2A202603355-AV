# Nộp bài · AV

Xem [tên fork, kênh nộp và hạn](../../SUBMISSION.md). Làm theo [checkpoint](CHECKPOINTS.md) để lưu commit trước reveal.

1. Từ gốc repo, sao chép [mẫu báo cáo](../../report/individual/AV-template.md) thành `report/individual/<MSSV>_<HoTen>.md`. Điền các mục bằng kết quả trong `src/av/results/`.
2. Trong `src/av/`, chạy `python verify.py --mssv MSSV --rerun` sau reveal.
3. Commit lời giải `av_lab/solution.py`, `results.json`, `results/A.csv`, `results/B.csv`, `results/C.csv`, `results/runs.csv` và báo cáo cá nhân. Giữ venv, cache và dữ liệu bonus ngoài commit.
4. Chạy `git status --short` rồi làm theo [các bước gửi link](../../SUBMISSION.md#gửi-link) để push và kiểm tra bài trên nhánh mặc định của fork Public trước khi nộp.
