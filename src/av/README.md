# Day 24 · AV · Hợp nhất cảm biến và dự đoán chuyển động

[Chọn nhánh](../../README.md) · [Guide HTML](guide/index.html) · [Checkpoint](CHECKPOINTS.md) · [Rubric](RUBRIC.md) · [Nộp bài](SUBMISSION.md)

FusionNight kéo dài 36 s trên cao tốc ba làn vào đêm mưa. Ego chạy khoảng 11 m/s. Quan sát xe cắt vào khoảng giây 10, xe tải rời làn khoảng giây 16, xe bị che khuất và xe vượt ở khoảng giây 14–17.

| Cảm biến | Tần số | Trễ danh định | Vector đo | Góc nhìn | Tầm |
|---|---:|---:|---|---:|---:|
| LiDAR | 10 Hz | 0,10 s | x, y | 180° | 70 m |
| Radar | 20 Hz | 0,05 s | range, bearing, range rate | 70° | 120 m |
| Camera | 10 Hz | 0,08 s | range, bearing | 100° | 60 m |

Scaffold quản lý track, xác nhận sau 4 hit và giữ track khi mất số đo tối đa 1,5 s. TN A/B dùng 4 seed tuning sạch. TN C dùng cùng tập tuning với lỗi công khai theo thứ tự radar bias, camera latency, LiDAR dropout, camera bias. Có 4 seed eval với lỗi ẩn.

![Mô phỏng FusionNight, xe cắt vào làn ego](../../docs/guide/assets/av-cutin.gif)

![Mô phỏng trên seed tuning, camera bắt đầu lệch ở giây 10](../../docs/guide/assets/av-camera-bias.gif)

Hai clip từ AI20K-AV-SIM (tác giả: anh Mậu Dũng), MIT licence. Clip đầu có track hợp nhất và nón dự đoán 6 s. Xem [ghi công](NOTICE).

## Cài đặt

Chạy từ thư mục `src/av/` với Python 3.10 trở lên. Đổi `MSSV` thành mã số của bạn. Sau khi cài gói, mô phỏng chạy offline.

Trên Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run_lab.py check --mssv MSSV
```

Trong các lệnh sau, dùng `.\.venv\Scripts\python.exe` thay cho `python`. Nếu đã kích hoạt venv bằng `.\.venv\Scripts\Activate.ps1`, dùng `python`.

Trên macOS hoặc Linux:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run_lab.py check --mssv MSSV
```

Trên starter, lệnh check báo các TODO chưa làm và trả mã 1. Nếu đã thấy phiên bản Python, NumPy và danh sách seed, hãy bắt đầu với TODO 1.

## Viết TODO

Mở [av_lab/solution.py](av_lab/solution.py). Chạy `python -m pytest -q tests -k todo1` cho bước đầu và bỏ `-k todo1` để chạy cả bộ. Trên starter, test TODO chưa làm báo `NotImplementedError` và bonus chưa làm được bỏ qua.

| TODO | Hàm | Việc cần làm | Điểm |
|---|---|---|---:|
| 1 | `cv_transition`, `process_noise` | Chuyển trạng thái CV và nhiễu quá trình | 2 |
| 2 | `h_polar`, `H_polar`, `joseph_update` | Số đo cực, Jacobian và cập nhật EKF | 2 |
| 3 | `nis_statistic`, `nis_consistency`, `innovation_whiteness` | Nhất quán và tự tương quan innovation | 2 |
| 4 | `gate_and_associate` | Gating và ghép toàn cục | 2 |
| 5 | `estimate_time_offset` | Tìm offset trên lưới ứng viên | 2 |
| 6 | `predict_cv`, `estimate_turn_rate`, `predict_ctrv` | Dự đoán CV và CTRV | 2 |
| 7 | `predict_multimodal`, `brier_min_fde` | Ba mode đổi hoặc giữ làn, sai số có xác suất | 2 |
| 8 | `diagnose` | Tìm cảm biến, loại lỗi và thời điểm | 2 |

## Thí nghiệm

Trước từng thí nghiệm, dùng `predict` để ghi dự đoán ít nhất 40 ký tự kèm cơ chế. [Checkpoint](CHECKPOINTS.md) có lệnh theo trình tự. Runner chọn thiết lập trên tuning và ghi hàng eval để báo cáo.

### A · Độ tươi và lag

So timestamp với lag 0 / 0,05 / 0,10 / 0,15 / 0,25 / 0,40 s, cùng lượt dùng giờ đến. Đọc RMSE, NIS trong dải, HOTA và số đo bỏ trong `results/A.csv`. Dự đoán vị trí điểm gãy và giải thích bằng chênh lệch trễ. Định lượng độ lệch vị trí theo v·Δt ở 11 m/s. TN B và C lấy lag đã chọn từ A.

### B · Quỹ đạo và cảnh báo phanh

So CV, CTRV và đa mode theo ADE tổng hợp, dùng toàn bộ lưới dự báo đến 6 s, và FDE tại 1, 3, 6 s. Miss ở FDE > 2 m. Ghi minFDE và brier-minFDE với ba mode. Điểm công bố với số mode khác cần quy ước so sánh riêng. Luật cảnh báo xét mode có p ≥ p*, tâm xe qua vạch làn ego trong 3 s và TTC < 3 s. Xe đã ở làn ego bị loại. Cảnh báo đúng khi phát trong 3,5 s trước lúc xâm nhập, kể cả thời điểm xâm nhập. Quét p* từ tập 0,05 / 0,1 / 0,2 / 0,3 / 0,5 trên tuning với chi phí 4 × bỏ sót + báo giả. Dùng các hàng tuning để đối chiếu chi phí của đa mode tại p* đã chọn và mốc 0,2. Eval ghi kết quả tại ngưỡng đã chọn. Xác suất viết tay của ba mode đã được hiệu chỉnh đến đâu? ADE và chi phí cảnh báo của đa mode phản ánh những khía cạnh nào của quyết định phanh?

### C · Chẩn đoán

Dự đoán dấu hiệu nào xuất hiện sớm với từng loại lỗi. Sau khi hoàn tất TODO và phần bonus nếu làm, chạy `all` theo [checkpoint](CHECKPOINTS.md) để tạo lại A–C và chẩn đoán. Commit rồi mới `reveal`.

Sau reveal, lọc các hàng `eval` trong `results/C.csv`. Dùng `diagnosis`, `correct` và `onset_error` để đối chiếu chẩn đoán. So `pre_nis_mean` với `nis_mean` và `pre_mota` với `mota` để mô tả ảnh hưởng trước và sau bù. NIS bỏ từng cảm biến và độ trắng là tín hiệu dùng trong phương pháp chẩn đoán. Khi mô tả các tín hiệu này, chỉ ra phần code liên quan. Với dropout, giải thích giới hạn của coast và gating. Nêu giới hạn của mô hình nhiễu radar khi chuyển sang thực tế.

## Tự kiểm và nộp

Dùng [mẫu báo cáo](../../report/individual/AV-template.md) và xem [quy tắc](RULES.md). Chạy `python verify.py --mssv MSSV --rerun` sau reveal. Hạn mặc định **23:59 ngày 10/12/2026 (UTC+7)**.
