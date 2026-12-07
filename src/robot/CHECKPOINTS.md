# Checkpoint 3 giờ · Robot

| Mốc | Việc làm | Tự kiểm |
|---|---|---|
| 0:00 | Cài đặt rồi chạy check | Python và thư viện sẵn sàng |
| 0:10 | TODO 1–3 | Test từng nhóm từ `todo1` đến `todo3` |
| 0:50 | TODO 4 và TN A | Có dự đoán trước kết quả, so thời gian bằng một phép tính |
| 1:25 | TODO 5–6 và TN B | Lập bảng theo mô hình, horizon và điều kiện |
| 2:00 | TODO 7 và TN C | Lưu chẩn đoán, commit, rồi mới reveal |
| 2:20 | Đọc và thảo luận 10 phút | [Câu hỏi về dự đoán học sâu](../../docs/READING.md) |
| 2:30 | Viết báo cáo và chạy verifier | Có báo cáo cá nhân, CSV, nhật ký và bằng chứng tái lập |

Chạy từng nhóm khi đến checkpoint tương ứng. Thay nội dung trong ngoặc kép bằng dự đoán của bạn và thay MSSV bằng mã thật.

```bash
python run_all.py predict A "Viết dự đoán A kèm cơ chế, tối thiểu 40 ký tự" --mssv MSSV
python run_all.py A --mssv MSSV
python run_all.py predict B "Viết dự đoán B kèm cơ chế, tối thiểu 40 ký tự" --mssv MSSV
python run_all.py B --mssv MSSV
python run_all.py predict C "Viết dự đoán C kèm cơ chế, tối thiểu 40 ký tự" --mssv MSSV
python run_all.py C --mssv MSSV
# Sau TODO và bonus cuối, chạy lại A–C và tạo chẩn đoán mới.
python run_all.py all --mssv MSSV
git add robot_lab/solution.py results.json results/
git commit -m "docs: record diagnosis before reveal"
python run_all.py reveal --mssv MSSV
```

Tạo [báo cáo cá nhân](../../report/individual/README.md), rồi chạy `python verify.py --mssv MSSV --rerun`. Xem [bước chốt kết quả](../../CHECKPOINTS.md#chốt-kết-quả-trước-khi-reveal) nếu cần chạy lại.
