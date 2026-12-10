# Báo cáo Day 24 · AV

- **Họ tên:** Nguyễn Thế Cường · **MSSV:** 2A202603355 · **Nhánh:** AV (nhánh chính, không làm nhánh phụ)
- **Môi trường:** Python 3.12.0, NumPy 2.5.5, Windows 11, mô phỏng 2D FusionNight (CPU, offline)
- **Commit chẩn đoán trước reveal:** `1122477` (`Feat: Complete Day24`, 2026-12-10 11:50:49 +07:00), chứa `solution.py` (fingerprint `05936759532c`), `results.json` và `results/*.csv` sau lượt `all`.
- **Commit reveal:** `ee567bc` (`results: reveal`, 11:52:06 +07:00). Lệnh `reveal` ghi commit `1122477` trong `runs.csv`.
- **Lời giải:** [`src/av/av_lab/solution.py`](../../src/av/av_lab/solution.py), gồm TODO 1–8 và ba bonus.
- **Kết quả máy sinh:** [`src/av/results.json`](../../src/av/results.json), [`A.csv`](../../src/av/results/A.csv), [`B.csv`](../../src/av/results/B.csv), [`C.csv`](../../src/av/results/C.csv), [`runs.csv`](../../src/av/results/runs.csv).
- **Verifier:** `verify.py --rerun` cho 60/60 PASS, không FAIL, không WARN. Chi tiết ở mục [Tái lập](#giới-hạn-và-tái-lập).

Quy ước chung cho mọi bảng:
- "tuning" là trung bình 4 seed tuning, "eval" là trung bình 4 seed eval.
- RMSE, ADE, FDE tính bằng mét.
- MOTA, HOTA, IDF1, NIS trong dải và NEES trong dải là tỉ lệ trong [0, 1].
- NIS/dof không có đơn vị, kỳ vọng ≈ 1.

## Tổng hợp ngưỡng trên eval (sau reveal)

Theo `aggregate(results.json)`:

| Chỉ số | Eval | Ngưỡng | Đạt |
|---|---:|---:|:---:|
| RMSE vị trí (m) | 0,662 | ≤ 0,894 | ✔ |
| MOTA | 0,782 | ≥ 0,677 | ✔ |
| HOTA | 0,647 | ≥ 0,560 | ✔ |
| IDF1 | 0,752 | ≥ 0,703 | ✔ |
| NIS trong dải | 0,962 | ≥ 0,762 | ✔ |
| NIS/dof | 0,991 | [0,6; 1,6] | ✔ |
| NEES trong dải | 0,743 | ≥ 0,540 | ✔ |
| FDE@6 s (m) | 1,405 | ≤ 1,775 | ✔ |
| Độ đúng chẩn đoán | 1,00 (4/4) | ≥ 0,75 | ✔ |

---

## A · Lag và độ tươi

**Dự đoán** (ghi lúc 11:41:29, trước lượt chạy A đầu tiên lúc 11:42:44; sha `8cd449e6cb32`):

> Trên các seed tuning sạch, tôi dự đoán điểm gãy ở lag khoảng 0,10–0,15 s. Khi bộ đệm đủ giữ phép đo đến muộn của LiDAR (0,10 s), camera (0,08 s) và radar (0,05 s), số đo bị bỏ và RMSE vị trí (m) sẽ giảm, còn HOTA sẽ tăng. Dùng giờ đến có thể làm giảm tỷ lệ NIS trong dải vì phép đo bị gán sai thời điểm. Ở 11 m/s, lệch 0,10 s tương ứng khoảng 1,1 m dịch chuyển.

**Kết quả trên tuning** (4 seed sạch; tiêu chí chọn: RMSE vị trí nhỏ nhất, do runner thực hiện):

| time_source | lag (s) | RMSE vị trí (m) | RMSE vận tốc (m/s) | NIS/dof | NIS trong dải | NEES trong dải | HOTA | MOTA | n_late (số đo bỏ) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **stamp** | **0,00** | **0,619** | 0,412 | 1,055 | 0,964 | 0,753 | **0,726** | 0,860 | 0 |
| stamp | 0,05 | 0,635 | 0,405 | 1,054 | 0,964 | 0,756 | 0,715 | 0,843 | 0 |
| stamp | 0,10 | 0,660 | 0,399 | 0,995 | 0,963 | 0,732 | 0,707 | 0,853 | 0 |
| stamp | 0,15 | 0,670 | 0,408 | 0,996 | 0,963 | 0,714 | 0,701 | 0,842 | 0 |
| stamp | 0,25 | 0,689 | 0,426 | 0,996 | 0,963 | 0,693 | 0,687 | 0,830 | 0 |
| stamp | 0,40 | 0,718 | 0,439 | 0,996 | 0,963 | 0,682 | 0,665 | 0,816 | 0 |
| arrival | 0,15 | 0,701 | 0,434 | 1,073 | 0,963 | 0,598 | 0,669 | 0,844 | 0 |

- **Cấu hình được chọn:** `stamp`, lag 0,00 s. TN B và C dùng lag 0,00 s này.
- **Eval với cấu hình đã chốt** (4 seed có lỗi ẩn): RMSE vị trí 0,706 m, HOTA 0,638, MOTA 0,747, IDF1 0,740, NIS trong dải 0,963, NEES trong dải 0,704. Eval xấu hơn tuning vì eval có lỗi cảm biến chưa sửa ở TN A.

**Phân tích**

1. **Không có điểm gãy.**
   - RMSE vị trí tăng đơn điệu theo lag, từ 0,619 m (lag 0) lên 0,718 m (lag 0,40 s). HOTA giảm từ 0,726 xuống 0,665.
   - `n_late = 0` ở mọi cấu hình. Không có số đo nào bị bỏ, nên tăng lag không cứu thêm số đo nào mà chỉ làm ước lượng cũ hơn.
   - Lý do `n_late = 0` ngay cả ở lag 0: tracker chỉ bỏ số đo có time stamp *nhỏ hơn* thời điểm hiện tại của nó ([scaffold.py](../../src/av/av_lab/scaffold.py), `Tracker.update`). Mô phỏng chạy trên lưới 0,05 s, radar trễ 0,05 s và cập nhật mỗi bước, nên tracker luôn đứng sau thời điểm thật khoảng một bước. Số đo LiDAR (trễ 0,10 s) và camera (trễ 0,08 s) tới nơi với stamp không cũ hơn thời điểm tracker, và runner xử lý mỗi lô theo thứ tự stamp.
2. **Phép tính v·Δt cho lag.**
   - Nếu dùng ước lượng cũ Δt = 0,40 s mà không ngoại suy, độ lệch sẽ là v·Δt = 11 m/s × 0,40 s = 4,4 m.
   - Thực tế RMSE chỉ tăng 0,718 − 0,619 = 0,10 m, vì `Tracker.tracks(t)` ngoại suy CV từ thời điểm tracker tới thời điểm báo cáo.
   - Sai số còn lại đến từ gia tốc không mô hình hoá trong khoảng lag, cỡ a·Δt²/2. Với a ≈ 1 m/s² và Δt = 0,4 s, a·Δt²/2 = 0,08 m, cùng cỡ với mức tăng 0,10 m.
3. **Phép tính v·Δt cho giờ đến** (cùng lag 0,15 s):
   - `arrival` có RMSE 0,701 m so với 0,670 m của `stamp` (+0,031 m), HOTA 0,669 so với 0,701, NEES trong dải 0,598 so với 0,714.
   - Số đo là toạ độ *tương đối* với ego. Gán nhầm thời điểm Δt nghĩa là dùng tư thế ego sai một khoảng v_ego·Δt, trong khi mục tiêu cũng đã đi v_mục_tiêu·Δt. Sai số vị trí vì thế là **v_tương_đối·Δt**, không phải 11 m/s × Δt = 1,1 m như tôi dự đoán.
   - Ví dụ với LiDAR (Δt = 0,10 s) và v_tương_đối ≈ 1–3 m/s: sai số cỡ 0,1–0,3 m. Với radar (Δt = 0,05 s) chỉ bằng một nửa. Con số này khớp với mức tăng RMSE nhỏ đo được.
   - Phép tính dùng các giả định: xe đi gần cùng hướng, bỏ qua thay đổi yaw của ego trong Δt.
4. **Đối chiếu với dự đoán:**
   - *Sai:* điểm gãy ở 0,10–0,15 s và "RMSE giảm khi lag tăng". Thực tế không có số đo bị bỏ và RMSE tăng đơn điệu.
   - *Đúng một phần:* giờ đến làm kết quả xấu hơn. Nhưng metric bị ảnh hưởng là NEES trong dải và HOTA; NIS trong dải gần như không đổi (0,963 cả hai).
   - *Sai về độ lớn:* 1,1 m là quãng ego đi được trong 0,10 s, không phải sai số vị trí.

---

## B · Quỹ đạo và quyết định

**Dự đoán** (ghi lúc 11:43:06, trước lượt B đầu tiên lúc 11:44:24; sha `1d9dc04900e9`):

> Khi xe vào cua ổn định, tôi dự đoán CTRV có FDE (m) thấp hơn CV ở mốc 3 và 6 s vì CTRV tính đến tốc độ quay. Khi xe cắt vào làn ego, mô hình đa mode có thể giảm minFDE nhờ có quỹ đạo đổi làn, nhưng brier-minFDE vẫn tăng nếu mode sát thực tế có xác suất thấp. Khi quỹ đạo dự báo cắt vào làn ego trong 3 s và TTC dưới 3 s, hạ ngưỡng xác suất sẽ giảm bỏ sót nhưng có thể tăng báo giả. Tôi dự đoán chi phí 4 × bỏ sót + báo giả thấp nhất ở một ngưỡng trung gian.

**Bảng dự đoán quỹ đạo** (lag 0,00 s; mọi track đã xác nhận, phát dự đoán mỗi 0,5 s; ADE tính trên toàn lưới 0,5–6 s; miss khi FDE@6 s > 2 m):

| Split | Mô hình | ADE (m) | FDE@1 s | FDE@3 s | FDE@6 s | Miss rate | minFDE@6 s | brier-minFDE@6 s |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| tuning | CV | 1,281 | 0,612 | 1,185 | 2,148 | 0,323 | 2,148 | 2,148 |
| tuning | CTRV | 2,252 | 0,666 | 1,875 | 4,597 | 0,576 | 4,597 | 4,597 |
| tuning | đa mode | **0,741** | **0,395** | **0,684** | **1,204** | **0,191** | **0,777** | **0,935** |
| eval | CV | 1,578 | 0,732 | 1,451 | 2,685 | 0,351 | 2,685 | 2,685 |
| eval | CTRV | 2,794 | 0,816 | 2,322 | 5,717 | 0,597 | 5,717 | 5,717 |
| eval | đa mode | **0,906** | **0,483** | **0,861** | **1,430** | **0,238** | **0,927** | **1,109** |

- Với CV và CTRV (chỉ một mode, p = 1): minFDE = FDE và brier-minFDE = minFDE.
- Với đa mode: FDE là sai số của quỹ đạo dùng để chấm FDE, còn minFDE là sai số nhỏ nhất qua ba mode.

**Chi phí cảnh báo phanh của đa mode theo p\*** (tuning, tổng trên 4 seed, mỗi seed có một lần xe cắt làn; chi phí = 4 × bỏ sót + báo giả):

| p\* | Báo giả | Bỏ sót | Chi phí | Lead time từng seed (s) |
|---:|---:|---:|---:|---|
| 0,05 | 34 | 0 | 34 | 2,60 / 0,50 / 0,75 / 2,05 |
| 0,10 | 11 | 0 | 11 | 0,60 / 0,50 / 0,25 / 0,55 |
| 0,20 | 10 | 0 | 10 | 0,10 / 0,00 / 0,25 / 0,05 |
| **0,30** | **8** | **0** | **8** | 0,10 / 0,00 / 0,25 / 0,05 |
| 0,50 | 8 | 1 | 12 | 0,10 / 0,00 / bỏ sót / 0,05 |

- **Cấu hình được chọn trên tuning:** `multi`, p\* = 0,3.
- **Eval tại p\* = 0,3:** tổng chi phí 20.
  - 2/4 seed bỏ sót: seed …590521 và …242499, mỗi seed 3 báo giả, chi phí 7.
  - 2/4 seed cảnh báo đúng với lead 0,40 s (5 báo giả) và 0,10 s (1 báo giả).

**Phân tích**

1. **CV so với CTRV** (tuning, trên mọi track, *không* tách riêng đoạn cua):
   - CTRV xấu hơn CV ở mọi horizon: FDE@3 s 1,875 so với 1,185 m, FDE@6 s 4,597 so với 2,148 m. Eval cùng xu hướng: 5,717 so với 2,685 m.
   - Cơ chế: ω ước lượng bằng sai phân hướng vận tốc trong 1 s (`estimate_turn_rate`, [solution.py:290](../../src/av/av_lab/solution.py#L290)) nên khuếch đại nhiễu vận tốc của track. Trên cao tốc phần lớn xe đi thẳng, nên một ω nhiễu nhỏ cũng tạo sai số ngang cỡ v·ω·t²/2, tăng theo bình phương horizon.
   - Dự đoán "CTRV thấp hơn CV ở 3 và 6 s khi vào cua ổn định" không được kiểm chứng trực tiếp, vì metric tổng hợp không tách riêng đoạn cua. Trên toàn bộ dữ liệu, dự đoán này sai.
2. **Đa mode:**
   - ADE và FDE tốt nhất ở mọi horizon: ADE eval 0,906 m so với 1,578 m của CV. FDE@6 s eval 1,430 m, đạt ngưỡng ≤ 1,775 m.
   - minFDE (0,927 m eval) thấp hơn FDE của chính đa mode (1,430 m). Điều này cho thấy luôn có một mode gần thực tế hơn mode dùng để chấm FDE.
   - brier-minFDE − minFDE = (1 − p_best)² trung bình: 0,158 trên tuning và 0,182 trên eval, tức p_best khoảng 0,57–0,60. Mode đúng thường chỉ có xác suất trung bình. Dự đoán "brier-minFDE tăng nếu mode sát thực tế có xác suất thấp" đúng về cơ chế.
3. **Xác suất viết tay đã được hiệu chỉnh đến đâu?**
   - Prior là (0,8; 0,1; 0,1), nhân với hợp lý Gauss của vận tốc ngang (σ = 0,4 m/s quanh 0 và ±0,6 m/s).
   - Xác suất mode đổi làn chỉ vượt 0,2–0,3 khi xe đã có vận tốc ngang rõ, tức đã gần vạch làn. Vì vậy lead time ở p\* = 0,2 và 0,3 chỉ 0,00–0,25 s, còn ở p\* = 0,05 là 0,5–2,6 s.
   - Trên eval, 2/4 lần cắt làn không đạt ngưỡng 0,3 trong cửa sổ cảnh báo [−3,5 s; 0 s], nên bị bỏ sót. Xác suất đổi làn bị *thiếu tự tin ở giai đoạn đầu* của thao tác.
4. **ADE và quyết định phanh đo hai khía cạnh khác nhau.**
   - ADE là trung bình trên mọi track và mọi lần phát, phần lớn là xe giữ làn, nên phản ánh độ chính xác hình học trung bình.
   - Chi phí cảnh báo phụ thuộc vào vài sự kiện hiếm (4 lần cắt làn) và vào việc xác suất có vượt p\* đủ sớm hay không.
   - Đa mode có ADE tốt nhất nhưng vẫn bỏ sót 2/4 trên eval.
5. **So p\* = 0,3 (chọn trên tuning) với mốc 0,2** (tuning, đa mode, cùng 4 seed):
   - p\* = 0,2: chi phí 10, gồm 10 báo giả và 0 bỏ sót.
   - p\* = 0,3: chi phí 8, gồm 8 báo giả và 0 bỏ sót.
   - Lead time của hai ngưỡng như nhau. 0,3 chỉ bớt 2 báo giả.
   - Trên 4 seed, khác biệt này nhỏ so với rủi ro bỏ sót: p\* = 0,5 đã bỏ sót 1/4.
6. **Đối chiếu với dự đoán:**
   - *Đúng:* hạ ngưỡng thì báo giả tăng (34 ở 0,05) và bỏ sót giảm (0 so với 1 ở 0,5).
   - *Đúng:* chi phí thấp nhất ở ngưỡng trung gian (0,3).

---

## C · Chẩn đoán

**Dự đoán** (ghi lúc 11:44:35, trước lượt C đầu tiên lúc 11:46:40; sha `c16b3ab415b3`):

> Khi bỏ từng cảm biến khỏi cập nhật track để kiểm tra, tôi dự đoán bias làm innovation chuẩn hóa lệch trung bình kéo dài và NIS/dof tăng. Với latency, innovation sẽ bám theo biến thiên của phép đo dự đoán và NIS/dof sẽ giảm khi bù đúng độ trễ. Với dropout, dấu hiệu sớm là khoảng trống timestamp trên 1 s. Sau khi bù đúng lỗi bias hoặc latency, tôi dự đoán nis_mean thấp hơn pre_nis_mean và MOTA tăng nếu số phép ghép sai giảm.

**Trình tự:**
- `diagnose` ghi lúc 11:50:13 (lượt `all`, lag 0,00 s) → commit `1122477` lúc 11:50:49 → `reveal` lúc 11:52:06.
- Cả ba bước dùng cùng fingerprint lời giải `05936759532c`.

**Phương pháp** ([solution.py:412](../../src/av/av_lab/solution.py#L412), `diagnose`):
- **Dropout** ([solution.py:444](../../src/av/av_lab/solution.py#L444)): một cảm biến có khoảng trống > 1 s giữa hai time stamp liên tiếp. Trên seed tuning sạch, khoảng trống tối đa là 0,3 s.
- **Bias và latency** ([solution.py:457](../../src/av/av_lab/solution.py#L457)): dùng innovation *bỏ-một-cảm-biến* của `scaffold.loo_innovations`. Track được dựng từ hai cảm biến kia, cảm biến cần xét chỉ được giám sát thụ động. Chuẩn hoá `nn = ν/sd` và `gn = g/sd`, rồi với mọi onset ứng viên (tổng tích luỹ ngược) tính:
  - GLR bias `|Σnn|²/n` ([solution.py:477](../../src/av/av_lab/solution.py#L477));
  - GLR latency `(Σgn·nn)²/Σ|gn|²`, với điều kiện τ = Σgn·nn/Σ|gn|² ∈ (0,1; 1) s ([solution.py:500](../../src/av/av_lab/solution.py#L500)).
- **Ngưỡng 150** cho cả hai GLR, chọn **trên seed tuning**: GLR lớn nhất trên 4 seed tuning sạch ≈ 86, trên cảm biến lỗi ≥ 340.
- **Độ trắng:** `innovation_whiteness` (TODO 3) là công cụ kiểm tra tương ứng. Innovation có tương quan theo thời gian là dấu hiệu sai mô hình; GLR latency khai thác đúng dạng tương quan có cấu trúc `ν ≈ τ·g`.
- **Ước lượng τ̂ để sửa latency:** `estimate_time_offset` (TODO 5, [solution.py:239](../../src/av/av_lab/solution.py#L239)) chọn τ ứng với NIS/dof nhỏ nhất ([solution.py:265](../../src/av/av_lab/solution.py#L265)), rồi tinh chỉnh bằng parabol.

**Tuning C** (lỗi công khai, onset 10 s): đúng 4/4. Chọn `refine_tau = True` vì RMSE vị trí trung bình 0,654 m so với 0,665 m khi `False`.

**Đối chiếu trên eval** (lọc hàng `split = eval` trong `results/C.csv`, `refine_tau = True`):

| Seed | Ground truth | Chẩn đoán (sensor, loại, onset) | correct | onset_error (s) | τ̂ / τ thật (s) | pre_nis_mean → nis_mean | pre_mota → mota | pre RMSE → RMSE (m) |
|---|---|---|:---:|---:|---|---|---|---|
| …590521 | radar latency, 9,21 s | radar, latency, 9,20 | ✔ | 0,01 | 0,413 / 0,40 | 1,143 → 0,951 | 0,736 → 0,850 | 0,750 → 0,600 |
| …350307 | radar dropout, 8,53 s | radar, dropout, 8,50 | ✔ | 0,03 | — | 0,988 → 0,988 | 0,713 → 0,713 | 0,715 → 0,715 |
| …083008 | radar dropout, 8,13 s | radar, dropout, 8,10 | ✔ | 0,03 | — | 0,993 → 0,993 | 0,760 → 0,760 | 0,767 → 0,767 |
| …242499 | camera latency, 8,86 s | camera, latency, 9,05 | ✔ | 0,19 | 0,325 / 0,50 | 1,085 → 1,018 | 0,777 → 0,803 | 0,591 → 0,610 |

**Phân tích**

1. **Độ đúng chẩn đoán trên eval là 4/4**, onset_error ≤ 0,19 s.
   - Eval chỉ có radar latency, camera latency và radar dropout; không có seed nào có bias.
   - Vì vậy kết quả 4/4 không kiểm chứng được nhánh bias trên eval.
2. **Radar latency:** τ̂ = 0,413 s, gần τ thật 0,40 s. Sau khi bù:
   - NIS/dof giảm 1,143 → 0,951;
   - MOTA tăng 0,736 → 0,850;
   - RMSE giảm 0,750 → 0,600 m.
3. **Camera latency:** τ̂ = 0,325 s, *thấp hơn* τ thật 0,50 s (trên tuning cũng thấp: 0,225 so với 0,50 s). Sau khi bù thiếu:
   - NIS/dof giảm 1,085 → 1,018 và MOTA tăng 0,777 → 0,803;
   - nhưng RMSE tăng nhẹ 0,591 → 0,610 m và HOTA giảm 0,700 → 0,686.

   Giả thuyết, chưa kiểm chứng: camera có ít số đo (10 Hz, tầm 60 m, dễ bị che) và sẵn có lệch tỉ lệ range theo từng xe. Hai yếu tố này làm đường NIS(τ) phẳng và lệch cực tiểu về phía τ nhỏ. Bù sai τ còn dịch vị trí số đo camera theo hướng chưa đúng, nên RMSE không giảm.
4. **Dropout** (2 seed radar): `fix_from` không sửa được dropout, nên các metric trước và sau bằng nhau.
   - Cửa sổ mất radar dài 2,5–2,7 s, vượt thời gian coast 1,5 s của scaffold. Track chỉ có radar trong vùng ngoài tầm LiDAR và camera (> 60–70 m) bị xoá rồi sinh lại với ID mới.
   - Trong lúc coast, P tăng nên cổng χ² nở rộng, dễ ghép nhầm khi có xe gần nhau.
   - Hệ quả thấy rõ ở IDF1: 0,627 và 0,642 trên hai seed dropout, so với 0,905 và 0,863 trên hai seed latency.
   - Muốn cải thiện cần coast dài hơn cho track có vận tốc ổn định, hoặc nới Q có kiểm soát; không thể "bù" như bias hay latency.
5. **Đối chiếu với dự đoán:**
   - *Đúng:* dropout được phát hiện qua khoảng trống > 1 s, sớm và chính xác (onset_error 0,03 s).
   - *Đúng:* latency được phát hiện qua tương quan giữa innovation và g. Sau khi bù, `nis_mean < pre_nis_mean` và MOTA tăng ở cả hai seed latency.
   - *Chưa kiểm chứng được trên eval:* phần dự đoán về bias, vì eval không có seed bias. Trên tuning, radar bias làm GLR bias tăng mạnh (≈ 7400) và sửa xong MOTA tăng 0,148 → 0,939.
   - *Không đúng hoàn toàn:* "MOTA tăng thì sửa tốt". Camera latency có MOTA tăng nhưng RMSE và HOTA lại xấu đi, do τ̂ bị ước lượng thiếu.

---

## Giới hạn và tái lập

**Ba giới hạn chính**

1. **Nhiễu radar mô phỏng so với thực tế (sim-to-real).**
   - Nhiễu radar trong FusionNight là Gauss độc lập theo từng lần đo, σ tăng tuyến tính theo tầm, không có đa đường, bóng ma theo RCS, nhập nhằng range-rate hay nhiễu tương quan theo thời gian.
   - Radar thật có đuôi nặng và outlier có cấu trúc. Khi đó GLR với ngưỡng 150 sẽ báo động giả nhiều hơn, và dải NIS χ² không còn đúng.
   - Mọi ngưỡng (150, khoảng trống 1 s, p\* = 0,3) chỉ có giá trị cho mô phỏng 2D này.
2. **Chẩn đoán được chỉnh trên ít dữ liệu và có điểm mù.**
   - Ngưỡng chọn trên 8 seed tuning với lag 0,15 s, nhưng `diagnose` chính thức chạy với lag 0,00 s (lag chốt từ A).
   - Khi tự kiểm thêm trên seed tuning (9 tổ hợp cảm biến × loại lỗi × 8 seed, onset ngẫu nhiên 8–12 s), phương pháp đúng 67/72. Lỗi chủ yếu là **bias LiDAR bị nhận thành bias radar** (4 lần): track giám sát radar được dựng từ LiDAR đang lệch nên radar "vạ lây".
   - Phương pháp giả định mỗi seed chỉ có một lỗi, bắt đầu đột ngột.
3. **Cỡ mẫu eval nhỏ.**
   - Chỉ có 4 seed eval và 4 lần xe cắt làn. Kết luận về p\*, độ đúng chẩn đoán 1,00 và hiệu quả sửa latency có phương sai lớn.
   - Eval không có seed bias nào. τ̂ của camera bị ước lượng thiếu cả trên tuning lẫn eval.

**Tái lập**

```powershell
cd src/av
.\.venv\Scripts\python.exe -m pytest -q tests
.\.venv\Scripts\python.exe verify.py --mssv 2A202603355 --rerun
```

Kết quả `verify.py --mssv 2A202603355 --rerun` (chạy sau reveal, trên commit `ee567bc`): **60/60 mục PASS, không FAIL, không WARN.**
- Đủ hồ sơ, dự đoán, thứ tự nhật ký và commit chẩn đoán trước reveal.
- Mọi ngưỡng eval đều đạt.
- pytest: 30 passed, 1 skipped. Test bị skip là test đối chiếu metric với repo Track 4, cần biến môi trường `TRACK4_SIM`.
- Chạy lại TN A, B, C và diagnose khớp kết quả đã lưu với dung sai 1e-4.

**Bằng chứng bonus** ([solution.py:516](../../src/av/av_lab/solution.py#L516)–), cả ba test bonus đều PASS trong `pytest`:
- `ci_fuse` (B1): quét ω ∈ [0, 1] trên 101 điểm, cực tiểu trace(P). Test cho ω = 0,5 với hai covariance đối xứng. P không bao giờ tự tin hơn KF giả định độc lập (P − P_KF nửa xác định dương).
- `oosm_reprocess` (B2): khôi phục snapshot ngay trước số đo muộn rồi chạy lại theo thứ tự thời gian. Test chèn số đo 0,15 s vào giữa 0,1 và 0,2 s. Hàm báo `ValueError` nếu số đo không thật sự muộn. `scaffold.ReprocessTracker` dùng hàm này.
- `cusum` (B3): `g_k = max(0, g_{k−1} + s_k − 1,5)`, báo động khi g > 4,5. Với tín hiệu nhảy từ 1 lên 3 tại mẫu 50, hàm báo động tại mẫu 53, tức độ trễ phát hiện 3 mẫu. Không báo động với chuỗi toàn 1.

## Sử dụng AI

Tôi dùng Claude (Claude Code) để hỗ trợ:
- đọc hướng dẫn;
- viết mã TODO 1–8 và ba bonus trong `solution.py`;
- khảo sát ngưỡng chẩn đoán trên seed tuning;
- soạn khung báo cáo từ các tệp kết quả.

Dự đoán A, B, C do tôi tự viết trước mỗi lượt chạy. Tôi đã đọc lại mã, chạy test và chịu trách nhiệm giải thích lời giải và kết quả.
