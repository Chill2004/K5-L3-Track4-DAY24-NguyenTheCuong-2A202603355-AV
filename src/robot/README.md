# Day 24 · Robot · Hợp nhất cảm biến và dự đoán chuyển động

[Chọn nhánh](../../README.md) · [Guide HTML](guide/index.html) · [Checkpoint](CHECKPOINTS.md) · [Rubric](RUBRIC.md) · [Nộp bài](SUBMISSION.md)

World 2D là phòng 10 × 10 m với robot vi sai khoảng 0,5 m/s và 6 beacon. Odometry chạy 50 Hz, gyro 100 Hz, LiDAR 10 Hz. LiDAR đo cự ly và góc đến beacon, đồng thời phát hiện người. Offset quét nằm trong khoảng 0–200 ms. Bốn người đi đều, quay đều, đi–dừng và đi ngẫu nhiên.

Các dạng lỗi gồm bánh trượt hệ số 1,08–1,15, gyro trôi đến 0,03 rad/s và LiDAR nhảy thêm 150 ms. Độ lớn lỗi là thật, tốc độ xuất hiện được nén lại để quan sát trong một lần chạy khoảng 60 s. Bộ tuning có lỗi công khai và bộ eval có lỗi ẩn.

![Mô phỏng MuJoCo, TurtleBot3 quét LiDAR giữa bốn người đi bộ](../../docs/guide/assets/robot-people.gif)

Clip minh họa phòng MuJoCo từ repo mô phỏng robot `track4-sim-resources` của Track 4, do **Trần Đình Minh Vương (CAIR, lead mảng làm dữ liệu cho Imitation learning from Demonstrations)** phát triển. Phần chấm chạy world NumPy 2D và EKF bạn viết.

## Cài đặt

Chạy từ thư mục `src/robot/` với Python 3.10 trở lên. Đổi `MSSV` thành mã số của bạn. Sau khi cài gói, mô phỏng chạy offline.

Trên Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run_all.py check --mssv MSSV
```

Trong các lệnh sau, dùng `.\.venv\Scripts\python.exe` thay cho `python`. Nếu đã kích hoạt venv bằng `.\.venv\Scripts\Activate.ps1`, dùng `python`.

Trên macOS hoặc Linux:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run_all.py check --mssv MSSV
```

Trên starter, lệnh check báo các TODO chưa làm và trả mã 1. Nếu đã thấy phiên bản Python, NumPy và danh sách seed, hãy bắt đầu với TODO 1.

## Viết TODO

Mở [robot_lab/solution.py](robot_lab/solution.py). Chạy `python -m pytest -q tests -k todo1` cho bước đầu và bỏ `-k todo1` để chạy cả bộ. Trên starter, test TODO chưa làm báo `NotImplementedError` và bonus chưa làm được bỏ qua.

| TODO | Hàm | Việc cần làm | Điểm |
|---|---|---|---:|
| 1 | `ekf_predict` | Dự báo pose từ odometry | 4 |
| 2 | `beacon_update`, `nis_statistic`, `nees_statistic` | Cập nhật beacon và kiểm nhất quán | 5 |
| 3 | `fuse_gyro` | Kết hợp góc quay gyro và odometry | 4 |
| 4 | `interpolate_pose`, `estimate_time_offset` | Nội suy pose và ước lượng offset | 5 |
| 5 | `gate_and_associate` | Gating và ghép detection người | 4 |
| 6 | `predict_cv`, `estimate_turn_rate`, `predict_ctrv`, `predict_static`, `prediction_metrics` | So ba mô hình theo horizon | 4 |
| 7 | `innovation_whiteness`, `cusum`, `diagnose` | Tìm lỗi và thời điểm báo động | 4 |

## Thí nghiệm

Trước từng thí nghiệm, dùng `predict` để ghi dự đoán ít nhất 40 ký tự kèm cơ chế. [Checkpoint](CHECKPOINTS.md) có lệnh theo trình tự. Runner chọn thiết lập trên tuning và ghi hàng eval để báo cáo.

### A · Offset thời gian LiDAR

Quét offset 0–200 ms. So pose gần nhất, nội suy và nội suy với offset ước lượng. Dùng `results/A.csv` để báo ATE, NIS và NEES theo seed, offset và cấu hình. Chọn một offset trong bảng rồi minh họa v·Δt và ω·Δt·r. Ví dụ với Δt = 0,10 s và v = 0,5 m/s, sai lệch tịnh tiến là 0,05 m. Nếu lấy ω = 0,4 rad/s và beacon cách r = 3 m để minh họa, thành phần do quay là khoảng 0,12 m. Ghi rõ các giả định và dùng chúng để giải thích vì sao đoạn quay có thể nhạy hơn. Các metric CSV tổng hợp trên cả lượt chạy.

### B · Chuyển động người và luật dừng

So CV, CTRV và đứng yên theo từng kiểu người và horizon 1, 2, 3 s. Miss ở FDE > 0,5 m. Đối chiếu nhận định về CV với [bài đọc chung](../../docs/READING.md).

Dùng khoảng cách bảo vệ Sₚ = Sₕ + Sᵣ + Sₛ + C + Z_d + Z_r, trong đó Sₕ = vₕ·(Tᵣ + Tₛ), Sᵣ = vᵣ·Tᵣ và Sₛ = vᵣ²/(2a). Luật xấu nhất lấy vₕ = 1,6 m/s. Luật dự đoán thay Sₕ bằng quãng người dự đoán tiến về robot và dùng Z_d = 3σ theo hướng tiếp cận. Với C = 0,1 m của world, Sₚ xấp xỉ 1,59 m ở luật xấu nhất. Khi lấy C = 1,2 m theo trường hợp vùng quét ngang của ISO 13855 §9.3, phép tính minh họa cho khoảng 2,69 m. Ở mức vₕ = 2,0 m/s được Marvel và Norcross thảo luận, giá trị là khoảng 2,95 m. Hai luật là bản rút gọn để dạy học, không phải chứng nhận an toàn. [Bài đọc về khoảng cách bảo vệ](../../docs/READING.md#theo-dõi-và-chẩn-đoán)

Lệnh B đã chấm cả C = 0,1 và 1,2 m. Lọc `stops` của từng hàng theo `C` và `rule`. Báo số dừng sót, dừng thừa, số track thiếu và mẫu số. So độ phủ một phía 3σ với 99,87 % theo `coverage.cv_right` (người đi đều) và `coverage.cv_wrong` (ba kiểu còn lại), kèm số mẫu. Phân tích rủi ro khi đổi dừng thừa lấy ít lần can thiệp hơn.

### C · Phát hiện trôi

Dự đoán NIS cửa sổ hay CUSUM báo sớm hơn và ở dạng lỗi nào. Sau khi hoàn tất TODO và phần bonus nếu làm, chạy `all` theo [checkpoint](CHECKPOINTS.md) để tạo lại A–C và chẩn đoán. Commit rồi mới `reveal`.

Trong `results/C.csv`, so hai phương pháp trên **tuning** với cùng seed và ngưỡng `h`. Dùng `delay`, `false_alarms_per_min` và `delay_censored` để ghi rõ các lượt có lỗi mà phép thử chưa phát hiện. Sau reveal, báo riêng kết quả **eval** của cấu hình đã chốt.

## Tự kiểm và nộp

Dùng [mẫu báo cáo](../../report/individual/ROBOT-template.md) và xem [quy tắc](RULES.md). Chạy `python verify.py --mssv MSSV --rerun` sau reveal. Hạn mặc định **23:59 ngày 10/12/2026 (UTC+7)**.
