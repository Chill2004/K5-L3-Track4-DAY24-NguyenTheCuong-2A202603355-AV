# Rubric · AV · 100 điểm

| Hạng mục | Điểm | Cách chấm |
|---|---:|---|
| Hiệu quả | 35 | TODO 1–8 mỗi nhóm 2 điểm (16). Ngưỡng eval (14) gồm RMSE 3, MOTA 2, NIS trong dải 3, NEES trong dải 2, FDE 2, độ đúng chẩn đoán 2. Có đủ A/B/C trong results.json (5). |
| Dự đoán | 20 | A/B/C mỗi mục 4 điểm khi ghi trước, có cơ chế và đối chiếu (12). Nhật ký đúng trình tự (8). |
| Phân tích | 20 | TN A giải thích lag và có phép tính v·Δt (6). TN B bàn ADE và quyết định, có brier-minFDE (6). Ghi rõ metric và điều kiện khi so sánh (5 điểm, trừ 1 cho mỗi so sánh còn thiếu). Ba giới hạn gồm nhiễu sim-to-real (3). |
| Bảo vệ miệng | 15 | Giải thích lựa chọn và chỉ được đoạn code hoặc kết quả liên quan. |
| Tái lập | 10 | Verifier chạy lại không FAIL (6), repo sạch (4). |

Câu hỏi bảo vệ mẫu. Vì sao NIS sau gating có thể lệch thấp? Khi lag bằng 0, các số đo radar và LiDAR đến theo thứ tự nào? Đoạn nào chọn offset τ̂?

## Ngưỡng trong verifier

- RMSE vị trí ≤ 0,894 m
- MOTA ≥ 0,677
- HOTA ≥ 0,560
- IDF1 ≥ 0,703
- NIS trong dải ≥ 0,762
- NIS/dof trong [0,6; 1,6]
- NEES trong dải ≥ 0,540
- FDE@6 s ≤ 1,775 m
- Độ đúng chẩn đoán ≥ 0,75

Ngưỡng chưa đạt hiện dưới dạng `WARN`. Coach tính mục **14 điểm ngưỡng eval** theo hàng Hiệu quả. HOTA, IDF1 và dải NIS/dof giúp chẩn đoán thêm. Mục **6 điểm tái lập** dựa vào việc verifier kiểm được hồ sơ, test và kết quả chạy lại, kể cả khi có `WARN` về hiệu năng.

## Bonus

`ci_fuse` (+3), `oosm_reprocess` (+3), `cusum` (+3). Trình bày có bằng chứng (+2), gồm lựa chọn [bonus Data-VF-lab24](../../README.md#bonus-dữ-liệu-thật-tuỳ-chọn-data-vf-lab24) nếu làm. Tổng bonus tối đa +10.

Áp dụng [trần 60](../../RULES.md) khi vi phạm quy trình.
