# Đọc thêm · Day 24

## Thảo luận 10 phút

1. **Hai phút.** Nhắc lại cách CV, CTRV và dự đoán đa mode biểu diễn tương lai. Khi có hai quỹ đạo khả dĩ, một dự đoán ở giữa có thể sai ở cả hai hướng.
2. **Bốn phút.** Chọn một bài bên dưới. Xác định mô hình dùng đầu vào nào, biểu diễn nhiều tương lai ra sao và tương tác giữa các tác nhân được đưa vào ở đâu.
3. **Bốn phút.** Nêu một tình huống mô phỏng mà mô hình học có thể giúp. Đề xuất cách đo cả sai số quỹ đạo và chất lượng quyết định. Giải thích vì sao cần xem xác suất cùng với khoảng cách, sai số cùng với số cảnh báo nhầm và số lần bỏ sót.

- **MTR** dùng truy vấn theo ý định và tinh chỉnh quỹ đạo. [Shi và cộng sự](https://arxiv.org/abs/2209.13508)
- **QCNet** dùng mô hình hóa ngữ cảnh theo tác nhân và giải mã theo truy vấn. [Zhou và cộng sự](https://openaccess.thecvf.com/content/CVPR2023/papers/Zhou_Query-Centric_Trajectory_Prediction_CVPR_2023_paper.pdf)
- **Wayformer** nghiên cứu các cách hợp nhất nhiều nguồn ngữ cảnh bằng attention. [Nayakanti và cộng sự](https://arxiv.org/abs/2207.05844)
- **Argoverse 2** cung cấp bài toán dự đoán và các thước đo cho quỹ đạo đa mode. Khi đọc điểm, đối chiếu số mode và horizon. [Argoverse 2](https://arxiv.org/abs/2301.00493)
- **Baseline CV cho người đi bộ.** So điều kiện dữ liệu thật trong bài với bốn kiểu chuyển động của world Robot. [Schöller và cộng sự](https://arxiv.org/abs/1903.07933)

## Theo dõi và chẩn đoán

- **UKF và particle filter.** UKF truyền một tập điểm sigma qua mô hình phi tuyến. Particle filter biểu diễn phân bố bằng các mẫu có trọng số. So với EKF về giả định, chi phí và khả năng biểu diễn nhiều mode. [Thrun, Burgard và Fox](https://mitpress.mit.edu/9780262201629/probabilistic-robotics/)
- **Covariance intersection.** Dùng khi muốn hợp nhất hai ước lượng mà tương quan chéo chưa biết. Nghĩ về trường hợp hai tracker cùng dùng một cảm biến. [Julier và Uhlmann](https://doi.org/10.1109/ACC.1997.609105)
- **Số đo tới muộn.** Phân biệt thời điểm sinh số đo với thời điểm nhận. So bỏ số đo, đệm và cập nhật lại trạng thái theo thời gian. [Retrodiction và OOSM](https://www.mathworks.com/help/fusion/ug/handle-out-of-sequence-measurements-with-filter-retrodiction.html)
- **Khoảng cách mô phỏng đến thực tế.** Đối chiếu nhiễu radar trong FusionNight với dải thông số ARS408. Chú ý điều kiện đo và đơn vị trước khi so. [ARS408-21](https://www.citoon.com/Upload/image/202109/6141a9ca478a6.pdf)
- **Khoảng cách bảo vệ.** Xem khung giám sát tốc độ và khoảng cách trong thực nghiệm robot và thảo luận cách đưa bất định vào so sánh. [Marvel và Norcross](https://pmc.ncbi.nlm.nih.gov/articles/PMC5117641/)
