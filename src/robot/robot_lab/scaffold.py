"""Quản lý track CV cho detection vị trí trong mô phỏng 2D; liên kết là TODO 5."""
from __future__ import annotations

import numpy as np


SPAWN_SEPARATION = 0.8
MERGE_DISTANCE = 0.5


class Tracker:
    """Tạo, xác nhận, dự đoán khi mất detection và xoá track quá hạn.

    Detection đầu vào phải ở cùng hệ toạ độ cố định; bộ gọi chịu trách nhiệm
    chuyển từ hệ robot. Không có vị trí, danh tính hoặc kiểu chuyển động thật.

    Hai luật chống track trùng: detection không ghép chỉ sinh track mới khi cách
    mọi track hiện có hơn ``SPAWN_SEPARATION`` mét; track đang chờ (không nhận
    detection ở bước này) bị xoá nếu nằm trong ``MERGE_DISTANCE`` mét của một
    track vừa được cập nhật. Thiếu hai luật này, track chờ có hiệp phương sai
    lớn hơn sẽ có khoảng cách Mahalanobis nhỏ hơn và "giành" detection luân phiên.
    """

    def __init__(self, association=None, confirm_hits=3, max_coast=1.0, sigma_a=1.0):
        if association is None:
            from .solution import gate_and_associate
            association = gate_and_associate
        if confirm_hits < 1 or max_coast < 0 or sigma_a < 0:
            raise ValueError("Tham số xác nhận, chờ và nhiễu không hợp lệ")
        self.association = association
        self.confirm_hits = int(confirm_hits)
        self.max_coast = float(max_coast)
        self.sigma_a = float(sigma_a)
        self.tracks = []
        self.next_id = 0
        self.t = None
        self.dropped = 0

    def _output(self):
        """Trả bản sao các track đã xác nhận, gồm cả track đang chờ detection."""
        return [{"id": tr["id"], "x": tr["x"].copy(), "P": tr["P"].copy(),
                 "history": [(t, x.copy()) for t, x in tr["history"]], "hits": tr["hits"]}
                for tr in self.tracks if tr["hits"] >= self.confirm_hits]

    def update(self, t, detections, cov=None):
        """Dự đoán CV, gọi cổng χ²/Hungarian rồi cập nhật Joseph cho từng cặp.

        ``cov`` là ma trận 2×2 chung hoặc N×2×2 theo detection. Số đo cũ bị
        bỏ để không dự đoán lùi thời gian; ``dropped`` đếm số detection bị bỏ.
        """
        t = float(t)
        detections = np.asarray(detections, float).reshape(-1, 2)
        if not np.isfinite(t) or not np.all(np.isfinite(detections)):
            raise ValueError("Thời gian và detection phải hữu hạn")
        if self.t is not None and t < self.t - 1e-9:
            self.dropped += len(detections)
            return self._output()
        if cov is None:
            cov = np.eye(2) * 0.06**2
        covariance = np.asarray(cov, float)
        if covariance.shape == (2, 2):
            covariance = np.broadcast_to(covariance, (len(detections), 2, 2))
        if covariance.shape != (len(detections), 2, 2) or not np.all(np.isfinite(covariance)):
            raise ValueError("Hiệp phương sai detection phải có dạng 2×2 hoặc N×2×2")
        if len(covariance) and (not np.allclose(covariance, covariance.transpose(0, 2, 1))
                                or np.any(np.linalg.eigvalsh(covariance) <= 0)):
            raise ValueError("Hiệp phương sai detection phải đối xứng xác định dương")
        dt = 0.0 if self.t is None else max(0.0, t - self.t)
        self.t = t
        F = np.eye(4)
        F[0, 2] = F[1, 3] = dt
        G = np.array([[dt**2 / 2, 0], [0, dt**2 / 2], [dt, 0], [0, dt]])
        Q = self.sigma_a**2 * G @ G.T
        self.tracks = [tr for tr in self.tracks if t - tr["last_seen"] <= self.max_coast + 1e-9]
        for tr in self.tracks:
            tr["x"] = F @ tr["x"]
            tr["P"] = F @ tr["P"] @ F.T + Q
        costs = np.zeros((len(self.tracks), len(detections)))
        for i, tr in enumerate(self.tracks):
            for j, z in enumerate(detections):
                residual = z - tr["x"][:2]
                S = tr["P"][:2, :2] + covariance[j]
                costs[i, j] = residual @ np.linalg.solve(S, residual)
        pairs, _, unmatched = self.association(costs, gate=9.21)
        H = np.eye(2, 4)
        for i, j in pairs:
            tr = self.tracks[i]
            R = covariance[j]
            S = H @ tr["P"] @ H.T + R
            K = np.linalg.solve(S, H @ tr["P"]).T
            tr["x"] += K @ (detections[j] - H @ tr["x"])
            I_KH = np.eye(4) - K @ H
            tr["P"] = I_KH @ tr["P"] @ I_KH.T + K @ R @ K.T
            tr["P"] = (tr["P"] + tr["P"].T) / 2
            tr["hits"] += 1
            tr["last_seen"] = t
        updated = {id(self.tracks[i]) for i, _ in pairs}
        fresh = [tr for tr in self.tracks if id(tr) in updated]
        self.tracks = [tr for tr in self.tracks if id(tr) in updated or all(
            np.linalg.norm(tr["x"][:2] - other["x"][:2]) > MERGE_DISTANCE for other in fresh)]
        for j in unmatched:
            if any(np.linalg.norm(detections[j] - tr["x"][:2]) <= SPAWN_SEPARATION
                   for tr in self.tracks):
                continue
            P = np.eye(4)
            P[:2, :2] = covariance[j]
            self.tracks.append({"id": self.next_id, "x": np.r_[detections[j], 0.0, 0.0],
                                "P": P, "hits": 1, "last_seen": t, "history": []})
            self.next_id += 1
        for tr in self.tracks:
            if tr["history"] and tr["history"][-1][0] == t:
                tr["history"][-1] = (t, tr["x"].copy())
            else:
                tr["history"].append((t, tr["x"].copy()))
        return self._output()
