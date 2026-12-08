<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-2e548a?style=flat-square">
  <img alt="Buổi" src="https://img.shields.io/badge/bu%E1%BB%95i-3%20gi%E1%BB%9D-1a3355?style=flat-square">
  <img alt="Phần cứng" src="https://img.shields.io/badge/CPU-offline%2C%20kh%C3%B4ng%20t%E1%BA%A3i%20d%E1%BB%AF%20li%E1%BB%87u-2f8f5b?style=flat-square">
  <img alt="Track" src="https://img.shields.io/badge/AI20K-Track%204%20%C2%B7%20Day%2024-667085?style=flat-square">
</p>

<h3 align="center">Hợp nhất cảm biến và dự đoán chuyển động:<br><em>khi cảm biến tới trễ, lệch hay hỏng dần, bộ lọc còn đáng tin đến đâu?</em></h3>

---

**Day 24 (10/12/2026) · CS09 Sensor Fusion & Motion Prediction · Bài nộp cá nhân.** Chọn **AV** hoặc **Robot** làm nhánh chính. **Hoàn thành cả hai nhánh sẽ được cộng điểm.** Xem [quy định điểm cộng](RUBRIC.md#điểm-cộng-khi-hoàn-thành-cả-hai-nhánh).

Hai nhánh có cùng mục tiêu:

- tự viết EKF, phép kiểm nhất quán (NIS, NEES, độ trắng của innovation), bước liên kết số đo và bộ dự đoán quỹ đạo;
- xử lý thời gian: trễ của cảm biến, bộ đệm, offset thời gian;
- chẩn đoán cảm biến lỗi, ghi chẩn đoán **trước** khi xem đáp án;
- chọn thiết lập trên seed tuning, báo số trên seed eval, và giải thích bằng số đo vì sao.

Cả hai nhánh chạy offline trên CPU laptop, cài dependency theo `requirements.txt` của nhánh.

| Nhánh AV · đêm mưa trên AI20K-AV-SIM | Nhánh Robot · phòng có người đi bộ |
|---|---|
| <img src="docs/guide/assets/av-cutin.gif" alt="Trình xem AI20K-AV-SIM nhìn từ trên xuống: xe làn bên cắt vào làn ego, track hợp nhất và nón dự đoán 6 s" width="420"> | <img src="docs/guide/assets/robot-people.gif" alt="Phòng MuJoCo: TurtleBot3 quét LiDAR đi giữa bốn người đi bộ, beacon ở mép phòng" width="420"> |
| <img src="docs/guide/assets/av-camera-bias.gif" alt="Trình xem AI20K-AV-SIM: cùng kịch bản đêm mưa, camera bị lệch từ giây thứ 10" width="420"> | Robot vi sai có odometry, gyro và LiDAR đo beacon. Bốn người đi theo bốn kiểu: đều, quay đều, đi–dừng, ngẫu nhiên |
| Kịch bản FusionNight: LiDAR, radar và camera tới với tần số và độ trễ khác nhau. Trên: xe cắt làn khoảng giây 10 cùng nón dự đoán 6 s. Dưới: một seed có lỗi đã công bố, camera lệch từ giây 10 | |

Clip AV quay từ trình xem của AI20K-AV-SIM (tác giả: anh Mậu Dũng), dùng seed tuning và thiết lập mặc định của lab. Clip robot quay từ phòng MuJoCo trong repo mô phỏng robot `track4-sim-resources` của Track 4; bài lab nhánh Robot chạy bản numpy 2D của cùng cảnh, và clip không cho thấy EKF của bạn. Mọi hình là **mô phỏng**, chỉ minh hoạ cảnh, không phải kết quả thí nghiệm.

## Chọn nhánh

| | Nhánh AV · cao tốc đêm mưa AI20K-AV-SIM | Nhánh Robot · phòng 10 × 10 m có người đi bộ |
|---|---|---|
| Thư mục | [`src/av/`](src/av/README.md) | [`src/robot/`](src/robot/README.md) |
| Nội dung | EKF cho số đo Descartes (LiDAR) và cực (radar, camera), cập nhật Joseph, NIS / NEES / độ trắng, cổng χ² + Hungarian, offset thời gian, CV / CTRV / đa mode, chẩn đoán lỗi | EKF định vị bằng odometry, gyro và beacon, offset thời gian của LiDAR, liên kết người đi bộ, CV / CTRV / đứng yên, phát hiện lỗi trôi bằng CUSUM |
| Thí nghiệm chính | A. Lag của bộ đệm và độ tươi. B. Dự đoán và quyết định phanh. C. Chẩn đoán lỗi, ghi trước rồi mới `reveal` | A. Offset thời gian của LiDAR. B. Dự đoán người đi bộ và luật dừng. C. NIS theo cửa sổ hay CUSUM |
| Số TODO | 8 | 7 |
| Bonus | Hợp nhất track bằng covariance intersection, xử lý lại số đo tới muộn, CUSUM cho lỗi trôi | Covariance intersection cho hướng, retrodiction, độ trễ phát hiện của CUSUM |
| Nguồn mã | AI20K-AV-SIM (tác giả: anh Mậu Dũng), MIT licence, xem [`src/av/NOTICE`](src/av/NOTICE) | Mô phỏng numpy viết riêng cho lab, cùng cảnh với phòng MuJoCo của `track4-sim-resources` |
| Rubric | 100: 35 hiệu quả · 20 dự đoán · 20 phân tích · 15 bảo vệ miệng · 10 tái lập, bonus tối đa +10 | 100: 30 TODO qua test · 15 thí nghiệm · 15 tái lập và quy trình · 40 báo cáo, bonus tối đa +10 |
| Tên repo nộp | `K5-<Level>-Track4-DAY24-HoVaTen-MSSV-AV` | `K5-<Level>-Track4-DAY24-HoVaTen-MSSV-ROBOT` |

Gợi ý chọn:

- Thích xe, radar và bài toán "xe bên cạnh có cắt vào làn mình không" thì chọn **AV**.
- Thích robot trong nhà, định vị và an toàn khi có người đi quanh thì chọn **Robot**.

Không nhánh nào dễ hơn hẳn.

> Đây là tài liệu hỗ trợ học tập của Track 4. Các con số và ngưỡng là khuyến nghị cho buổi lab, không phải yêu cầu đánh giá chính thức của chương trình. Mọi kết quả là kết quả **mô phỏng**, không suy ra cho xe hay robot thật.

## Bắt đầu

1. Mở [repo Học viên](https://github.com/VinUni-AI20k/K5-L3L4-Track4-Day24-Sensor-Fusion-Prediction) bằng tài khoản GitHub dùng để nộp. Chọn **Fork**, đặt fork **Public**, rồi đổi tên theo [quy tắc tên repo](SUBMISSION.md#tên-repo).
2. Trên **fork của bạn**, vào **Code → HTTPS**, sao chép URL. Thay `URL_HTTPS_FORK_CUA_BAN` bằng URL đã sao chép và `TEN_REPO_FORK` bằng tên repo đã đặt.

```bash
git clone "URL_HTTPS_FORK_CUA_BAN"
cd "TEN_REPO_FORK"
```

3. Mở [README AV](src/av/README.md) hoặc [README Robot](src/robot/README.md). Tất cả lệnh Python chạy trong `src/av/` hoặc `src/robot/` tùy nhánh. Để dùng guide HTML offline, mở tệp `docs/guide/index.html` trong bản clone bằng trình duyệt.

Trước checkpoint đầu, chạy `git var GIT_AUTHOR_IDENT` trong bản clone. Nếu Git báo `Author identity unknown`, đặt `git config --local user.name "Ho Va Ten"` và `git config --local user.email "EMAIL_GITHUB"`. Dùng email tài khoản hoặc địa chỉ noreply do GitHub cấp.

## Lịch buổi học (3 giờ)

Sau TODO cuối, dành thời gian cho lượt `all` và verifier `--rerun`. Có thể hoàn tất nội dung báo cáo trong lúc máy chạy verifier. Nếu gần hết giờ trên lớp, ghi lại bước đang làm và hoàn tất trước hạn nộp.

**Nhánh AV**

```mermaid
flowchart LR
    S["0:00 Cài đặt<br/>check"] --> E["0:10 EKF + nhất quán<br/>TODO 1–3"]
    E --> A["0:50 Liên kết + thời gian<br/>TODO 4–5, TN A"]
    A --> P["1:25 Dự đoán<br/>TODO 6–7, TN B"]
    P --> C["2:00 Chẩn đoán<br/>TODO 8, TN C, chạy lại"]
    C --> D["2:20 Thảo luận 10′<br/>dự đoán học sâu"]
    D --> R["2:30 Báo cáo<br/>verify.py --mssv MSSV --rerun"]
```

**Nhánh Robot**

```mermaid
flowchart LR
    S["0:00 Cài đặt<br/>check"] --> E["0:10 EKF + gyro<br/>TODO 1–3"]
    E --> A["0:50 Offset thời gian<br/>TODO 4, TN A"]
    A --> P["1:25 Người đi bộ<br/>TODO 5–6, TN B"]
    P --> C["2:00 Lỗi trôi<br/>TODO 7, TN C, chạy lại"]
    C --> D["2:20 Thảo luận 10′<br/>dự đoán học sâu"]
    D --> R["2:30 Báo cáo<br/>verify.py --mssv MSSV --rerun"]
```

Xem [checkpoint chung](CHECKPOINTS.md) và điểm tự kiểm từng nhánh. [av/CHECKPOINTS.md](src/av/CHECKPOINTS.md) · [robot/CHECKPOINTS.md](src/robot/CHECKPOINTS.md).

## Tài liệu từng nhánh

| | AV | Robot |
|---|---|---|
| Hướng dẫn | [README](src/av/README.md) | [README](src/robot/README.md) |
| Hướng dẫn trực quan | [guide](src/av/guide/index.html) | [guide](src/robot/guide/index.html) |
| Checkpoint 3 giờ | [CHECKPOINTS](src/av/CHECKPOINTS.md) | [CHECKPOINTS](src/robot/CHECKPOINTS.md) |
| Rubric | [RUBRIC](src/av/RUBRIC.md) | [RUBRIC](src/robot/RUBRIC.md) |
| Nộp bài | [SUBMISSION](src/av/SUBMISSION.md) | [SUBMISSION](src/robot/SUBMISSION.md) |
| Quy tắc riêng | [RULES](src/av/RULES.md) | [RULES](src/robot/RULES.md) |
| Đọc thêm (không code) | [READING](docs/READING.md): dự đoán học sâu, UKF / particle filter, covariance intersection, số đo tới muộn | |

## Luật chơi

Bản đầy đủ: [quy tắc chung](RULES.md) và quy tắc riêng của nhánh.

> [!IMPORTANT]
> - **Seed cá nhân theo MSSV.** Mọi lệnh chạy thí nghiệm nhận `--mssv`. Seed tuning và seed eval sinh từ MSSV của bạn, nên bài của mỗi người khác nhau.
> - **Ghi dự đoán trước khi chạy.** `predict A/B/C` phải có trước lần chạy thí nghiệm tương ứng. Nếu lệnh `predict` báo `FAIL`, xử lý lỗi rồi chạy lại lệnh đó trước khi chạy thí nghiệm. `runs.csv` lưu thứ tự này.
> - **Chẩn đoán trước, xem đáp án sau.** `diagnose` phải ghi trước `reveal`. Ghi sau là bài bị giới hạn ở 60 điểm.
> - **Chọn trên seed tuning, báo trên seed eval.** Dùng seed eval để chọn tham số là bài bị giới hạn ở 60 điểm.
> - **Mọi so sánh phải ghi rõ theo metric nào và trong điều kiện nào.** Câu "đa mode tốt hơn" thiếu cả hai, nên không được tính điểm.
> - **Số đo thực nghiệm lấy từ kết quả do code nộp sinh ra.** Với phép tính minh họa, ghi công thức và giả định. Không sửa tay file kết quả, test, verifier, runner hoặc các file ghi "given".
> - Không commit token, mật khẩu, khoá API hay dữ liệu thật.

## Nộp bài

Nộp bài của nhánh chính. Nếu hoàn thành cả hai nhánh, giữ nhánh phụ trong cùng fork, chạy `python verify.py --mssv MSSV --rerun` trong thư mục của cả hai nhánh và thêm mục `# Nhánh phụ` vào cuối cùng tệp báo cáo. Tạo báo cáo trong `report/individual/`, chạy `python verify.py --mssv MSSV --rerun` từ thư mục nhánh và gửi URL fork theo [hướng dẫn nộp](SUBMISSION.md). Xem [rubric chung](RUBRIC.md) để biết phần Coach kiểm thủ công. Hạn mặc định là **23:59 ngày 10/12/2026 (UTC+7)**, trừ khi Key Coach thông báo mốc khác.

`FAIL` báo lỗi hồ sơ, test hoặc tái lập. `WARN` báo chỉ số dưới mục tiêu hoặc vượt giới hạn sai số. Vẫn nộp hồ sơ hợp lệ khi có `WARN` và giải thích kết quả theo rubric.

## Bonus dữ liệu thật (tuỳ chọn): `Data-VF-lab24`

> Chỉ làm bonus khi Key Coach đã công bố gói dữ liệu và quyền sử dụng cho lớp.

Phần chấm chính (TODO, ngưỡng, thí nghiệm A–C) **không** cần bộ dữ liệu này. Nếu còn thời gian, bạn có thể làm thêm một bài kiểm trên dữ liệu thật, tính vào điểm trình bày của bonus (+2):

1. chiếu điểm LiDAR lên ảnh camera bằng `calib.json` (nối với phần "căn chỉnh không gian" của bài giảng);
2. phân cụm LiDAR thành detection, chạy tracker vận tốc đều ở 1 Hz, xem NIS và độ trắng của innovation.

Thông tin cần biết:

- Dùng nguồn tải được Key Coach công bố sau khi quyền sử dụng đã được xác nhận. Chỉ cần tải **một** sequence (khoảng 140 MB). Mỗi sequence có 60 frame ở 1 Hz, 7 camera, LiDAR dạng `.bin` (float32: x, y, z, intensity) và `calib.json`. Camera và LiDAR đã đồng bộ sẵn. Không có nhãn, không có pose của xe.
- Giải nén **ngoài** repo, rồi đặt đường dẫn vào biến môi trường `DATA_VF_LAB24`. Nếu viết script bonus, đặt script trong `src/av/extras/` hoặc `src/robot/extras/` của nhánh đang làm. Script đọc biến này, in hướng dẫn và kết thúc khi chưa cấu hình.
- **Không bao giờ** commit dữ liệu, ảnh hay ảnh chiếu từ bộ này vào repo, và không đưa ảnh vào báo cáo công khai (ảnh có mặt người và biển số chưa làm mờ). Chỉ báo con số và mô tả.
- Không có ground truth, nên không tính được RMSE, NEES hay metric dự đoán. Cảm biến đã đồng bộ, nên cũng không ước lượng được offset thời gian.
- Định dạng tham chiếu [ONCE](https://arxiv.org/abs/2106.11037). Gói Data-VF áp dụng quyền sử dụng do đơn vị cấp dữ liệu công bố. Nếu dùng dữ liệu ONCE, tải từ nguồn được phép và tuân thủ [điều khoản ONCE](https://once-for-auto-driving.github.io/terms_of_use.html) về chia sẻ dữ liệu và bản sửa đổi.

## Bản đồ repo

```text
README.md                    chọn nhánh và bắt đầu
CHECKPOINTS.md               mốc chung và thứ tự chạy cuối
RULES.md                     quy tắc làm bài
RUBRIC.md                    cách tính điểm và phần Coach kiểm
SUBMISSION.md                cấu trúc, tên fork, hạn và nơi nộp
docs/                        guide HTML và bài đọc thêm
report/individual/           mẫu và nơi đặt báo cáo cá nhân
src/av/                      mã, test và verifier nhánh AV
src/robot/                   mã, test và verifier nhánh Robot
```

<details>
<summary><b>Lỗi thường gặp</b></summary>

| Triệu chứng | Nguyên nhân | Cách gỡ |
|---|---|---|
| `No such file or directory: requirements.txt` | chạy ở thư mục gốc | `cd src/av` hoặc `cd src/robot` trước |
| PowerShell chặn `Activate.ps1` | chính sách chạy script của Windows | dùng thẳng `.\.venv\Scripts\python.exe` thay cho `python` |
| Test TODO báo `NotImplementedError` | chưa làm TODO đó | bình thường trên starter, làm xong TODO thì test chuyển PASS |
| Test bonus báo `SKIPPED` | chưa làm bonus | bình thường, bonus không bắt buộc |
| `ModuleNotFoundError: av_lab` / `robot_lab` / `avsim` | chạy script từ sai thư mục | mọi lệnh chạy từ trong `src/av/` hoặc `src/robot/` |
| Lệnh thí nghiệm báo thiếu dự đoán | chưa ghi dự đoán trước khi chạy | dùng lệnh `predict` trong checkpoint của nhánh và ghi dự đoán tối thiểu 40 ký tự |
| `reveal` từ chối chạy | chưa có `diagnose` trong `results.json` | chạy `diagnose` trước; đây là luật của bài |
| Runner báo lỗi ghi JSON hoặc CSV | tệp đang bị khóa hoặc đường dẫn ghi bị lỗi | đóng ứng dụng đang giữ tệp hoặc khôi phục đường dẫn, rồi chạy lại đúng lệnh vừa lỗi. Giữ nhật ký và kết quả máy sinh |
| `verify.py` báo kết quả không khớp | sửa code sau lần chạy | nếu chưa reveal, theo [quy trình chốt kết quả](CHECKPOINTS.md#chốt-kết-quả-trước-khi-reveal). Nếu đã reveal, giữ nhật ký và báo Coach trước khi sửa tiếp |
| NIS trung bình thấp hơn số chiều của số đo | nếu test đều PASS thì có thể không phải lỗi code, mà là hiện tượng bài muốn bạn giải thích | ghi vào báo cáo kèm số đo và cơ chế bạn đề xuất |

</details>

## Ghi công

- **Nhánh AV:** gói `src/av/avsim/` lấy nguyên từ **AI20K-AV-SIM (tác giả: anh Nguyễn Mậu Dũng)**, MIT licence, "Copyright (c) 2026 av-sim contributors", commit `e1486df`. Kịch bản FusionNight, mô hình cảm biến, cách tiêm lỗi và bộ chạy số đo trễ đều của AV-SIM. Xem [`src/av/LICENSE`](src/av/LICENSE) và [`src/av/NOTICE`](src/av/NOTICE). Khung rubric 35/20/20/15/10 theo lab Ngày 9 của anh Dũng.
- **Nhánh Robot:** phòng 10 × 10 m, cảm biến và người đi bộ (`src/robot/robot_lab/world.py`) viết riêng cho lab bằng numpy. Clip quay từ repo mô phỏng robot `track4-sim-resources` của Track 4, do **Trần Đình Minh Vương (CAIR, lead mảng làm dữ liệu cho Imitation learning from Demonstrations)** phát triển. Quy tắc seed cá nhân giống `avsim.seeds.student_seed`.
- **Bonus dữ liệu thật:** tham chiếu định dạng ONCE (Mao và cộng sự, 2021).

VinUniversity · AI20K · Track 4.

## Góp ý bài lab (30 giây)

[Góp ý bài lab](https://docs.google.com/forms/d/e/1FAIpQLSd8Mh7YkGEn-hnaePgbli4KqJ8-rkzCrFOIjr3YyCcrDs1UHA/viewform)
