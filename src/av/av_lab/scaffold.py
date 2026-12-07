"""Day 24 · Nhánh AV · Khung có sẵn (KHÔNG sửa file này; sửa là bị trần 60 điểm).

File này lo phần "quản lý track" để bạn dồn thời gian cho toán và thí nghiệm:

* :class:`Tracker`: EKF đa cảm biến, mô hình CV trong hệ thế giới. Tạo track từ số đo chưa ghép, xác nhận
  sau 4 lần ghép (ít nhất 3 lần từ LiDAR/radar và từ 2 cảm biến khác nhau), coast tối đa 1,5 s, gộp track
  trùng. Mọi phép toán lọc gọi hàm của BẠN trong ``solution.py``: ``cv_transition``, ``process_noise``,
  ``h_polar``, ``H_polar``, ``joseph_update``, ``gate_and_associate``.
* Số đo có time stamp CŨ HƠN thời điểm hiện tại của tracker bị bỏ và đếm vào ``n_late`` (EKF không lùi
  thời gian được). Đây là đối tượng của TN A; xử lý chúng đúng cách là bonus B2.
* Các hàm phụ: innovation bỏ-một-cảm-biến cho chẩn đoán (TODO 8), bộ chạy quét τ (TODO 5), áp bản sửa
  lỗi, dự đoán quỹ đạo cho mọi track (TODO 6–7).

Bộ chạy ``avsim.runner.run_tracker`` (của AI20K-AV-SIM) gọi ``predict`` / ``update`` / ``prune`` / ``tracks``.
"""
from __future__ import annotations

import copy
import math

import numpy as np

from avsim.metrics import chi2_ppf
from avsim.runner import ego_pose_at, run_tracker
from avsim.sensors import CAMERA, LIDAR, RADAR, SENSOR_NAMES

from . import solution as sol

__all__ = [
    "NOISE_TUNED", "NOISE_DATASHEET", "DIMS", "Tracker", "ReprocessTracker",
    "ego_rows", "predict_meas_rows", "time_derivative", "loo_innovations", "nis_scan_runner",
    "fix_from", "run_fixed", "predict_tracks", "ego_pose_at", "run_tracker",
]

DIMS = (2, 3, 2)  # số chiều phép đo: lidar, radar, camera

# Độ lệch chuẩn 1σ theo khoảng cách đo r (m). NOISE_TUNED đã chỉnh cho cảnh mưa đêm của kịch bản;
# NOISE_DATASHEET là con số "trên giấy" (hằng số, lạc quan) để so sánh trong báo cáo.
NOISE_TUNED = {
    "lidar": lambda r: np.full(2, 1.1 * (0.08 + 0.004 * r) * 1.5),
    "radar": lambda r: np.array([1.1 * (0.25 + 0.004 * r), 1.1 * 0.0275, 1.1 * 0.12]),
    "camera": lambda r: np.array([1.1 * r * math.hypot((0.06 + 0.0015 * r) * 1.3, 0.03), 1.1 * 0.008]),
}
NOISE_DATASHEET = {
    "lidar": lambda r: np.array([0.25, 0.25]),
    "radar": lambda r: np.array([0.4, 0.03, 0.15]),
    "camera": lambda r: np.array([r * 0.08, 0.012]),
}


def _lidar_h(X, ego):
    """LiDAR đo [x, y] trong hệ ego: phép quay tuyến tính, H giống nhau cho mọi track."""
    ex, ey, eyaw = ego[0], ego[1], ego[2]
    c, s = math.cos(eyaw), math.sin(eyaw)
    dx, dy = X[:, 0] - ex, X[:, 1] - ey
    H = np.zeros((len(X), 2, 4))
    H[:, 0, 0], H[:, 0, 1], H[:, 1, 0], H[:, 1, 1] = c, s, -s, c
    return np.stack([c * dx + s * dy, -s * dx + c * dy], axis=1), H


class Tracker:
    """Tracker EKF đa cảm biến (khoá). Xem docstring đầu file.

    Args:
        noise: dict ``tên cảm biến -> f(r) -> σ``; mặc định :data:`NOISE_TUNED`.
        sigma_a: Độ lệch chuẩn gia tốc trắng (m/s²) cho ``process_noise``.
        gate_prob: Xác suất cổng χ² (``None`` tắt cổng).
        confirm_hits: Số lần ghép tối thiểu để xác nhận track.
        max_coast: Số giây tối đa một track đã xác nhận được chạy không có cập nhật.
        passive: Mã cảm biến chỉ được GIÁM SÁT (innovation được ghi lại, không dùng để cập nhật). Dùng để lấy
            innovation "sạch" của một cảm biến so với track dựng từ hai cảm biến còn lại.
    """

    def __init__(self, noise=None, sigma_a: float = 1.0, gate_prob: float | None = 0.99, confirm_hits: int = 4,
                 max_coast: float = 1.5, passive=()):
        self.noise = noise or NOISE_TUNED
        self.sigma_a, self.confirm_hits, self.max_coast = sigma_a, confirm_hits, max_coast
        self.passive = set(passive)
        self.gates = {c: (chi2_ppf(gate_prob, DIMS[c]) if gate_prob else float("inf")) for c in (LIDAR, RADAR, CAMERA)}
        self.monitor_gate = 60.0  # cổng rộng khi giám sát: cảm biến lỗi vẫn phải "thấy" được
        self._fit = [0.0, 0]
        self.t = 0.0
        self.X = np.zeros((0, 4))
        self.P = np.zeros((0, 4, 4))
        self.meta: list[dict] = []
        self._next_id = 0
        self.n_late = 0   # số đo bị bỏ vì cũ hơn thời điểm của tracker
        self.n_used = 0   # số đo đã xử lý

    # ------------------------------------------------------------------ mô hình
    def _R(self, sensor, Z):
        fn = self.noise[SENSOR_NAMES[sensor]]
        out = np.zeros((len(Z), DIMS[sensor]))
        for j, z in enumerate(Z):
            r = math.hypot(z[0], z[1]) if sensor == LIDAR else z[0]
            out[j] = fn(max(float(r), 1.0))
        return out ** 2

    def _FQ(self, dt):
        return np.asarray(sol.cv_transition(dt), float), np.asarray(sol.process_noise(dt, self.sigma_a), float)

    def _h(self, sensor, ego):
        if sensor == LIDAR:
            return _lidar_h(self.X, ego)
        m = DIMS[sensor]
        zh = np.array([sol.h_polar(x, ego, m) for x in self.X]).reshape(-1, m)
        H = np.array([sol.H_polar(x, ego, m) for x in self.X]).reshape(-1, m, 4)
        return zh, H

    def predict(self, t: float) -> None:
        """Đưa mọi track tới thời điểm ``t`` (không làm gì nếu ``t`` không muộn hơn thời điểm hiện tại)."""
        dt = t - self.t
        if dt <= 0:
            return
        if len(self.X):
            F, Q = self._FQ(dt)
            self.X = self.X @ F.T
            self.P = F @ self.P @ F.T + Q
        self.t = t

    def _spawn(self, sensor, z, ego, var):
        ex, ey, eyaw, evx, evy = ego
        c, s = math.cos(eyaw), math.sin(eyaw)
        v0 = np.array([evx, evy])
        Pv = np.eye(2) * 16.0
        if sensor == LIDAR:
            lx, ly = z[0], z[1]
            Ppos = np.eye(2) * var[0]
        else:
            r, b = z[0], z[1]
            lx, ly = r * math.cos(b), r * math.sin(b)
            u = np.array([math.cos(eyaw + b), math.sin(eyaw + b)])
            w = np.array([-u[1], u[0]])
            Ppos = var[0] * np.outer(u, u) + (r * r * var[1]) * np.outer(w, w)
            if sensor == RADAR:  # range_rate ghim vận tốc dọc đường ngắm
                v0 = np.array([evx, evy]) + z[2] * u
                Pv = var[2] * np.outer(u, u) + 16.0 * np.outer(w, w)
        x = np.array([ex + c * lx - s * ly, ey + s * lx + c * ly, v0[0], v0[1]])
        P = np.zeros((4, 4))
        P[:2, :2], P[2:, 2:] = Ppos, Pv
        self._next_id += 1
        self.X = np.vstack([self.X, x[None]])
        self.P = np.concatenate([self.P, P[None]])
        self.meta.append({"id": self._next_id, "hits": 1, "strong": int(sensor != CAMERA), "sensors": {sensor},
                          "last": self.t, "born": self.t, "confirmed": False})

    # ------------------------------------------------------------------ một lần quét
    def update(self, sensor: int, t: float, z, ego) -> list:
        """Ghép một lần quét với các track và cập nhật các track được ghép.

        Returns:
            List ``(track_id, nis, dof, nu, sd, x4_truoc_cap_nhat)`` cho mỗi cặp được ghép.
        """
        m = DIMS[sensor]
        Zfull = np.asarray(z, float).reshape(-1, 3)
        Z = Zfull[:, :m]
        if t < self.t - 1e-9:  # số đo đến muộn hơn track: bỏ và đếm
            self.n_late += len(Z)
            return []
        self.n_used += len(Z)
        nm, nt = len(Z), len(self.X)
        recs = []
        var = self._R(sensor, Z)
        unmatched = list(range(nm))
        passive = sensor in self.passive
        if nt and nm:
            zh, H = self._h(sensor, ego)
            nu = Z[None, :, :] - zh[:, None, :]
            if sensor != LIDAR:
                nu[:, :, 1] = sol.wrap_angle(nu[:, :, 1])
            S0 = H @ self.P @ H.transpose(0, 2, 1)
            S = S0[:, None] + np.einsum("jk,kl->jkl", var, np.eye(m))[None]
            # ma trận khoảng cách = nis_statistic cho mọi cặp (track, số đo), viết dạng vector hoá cho nhanh
            d2 = np.einsum("ijk,ijk->ij", nu, np.linalg.solve(S, nu[..., None])[..., 0])
            conf = np.array([tr["confirmed"] for tr in self.meta])
            if conf.any():
                self._fit[0] += float(np.minimum(d2[conf].min(axis=0) / m, 10.0).sum())
                self._fit[1] += nm
            gate = self.monitor_gate if passive else self.gates[sensor]
            pairs, _, unmatched = sol.gate_and_associate(d2, gate)
            for i, j in pairs:
                i, j = int(i), int(j)
                Sij = S[i, j]
                if passive:
                    if self.meta[i]["confirmed"]:
                        recs.append((self.meta[i]["id"], float(d2[i, j]), m, nu[i, j].copy(), np.sqrt(np.diag(Sij)), self.X[i].copy()))
                    continue
                x_before = self.X[i].copy()
                x_new, P_new, nu_ij, _ = sol.joseph_update(self.X[i], self.P[i], Z[j], zh[i], H[i], np.diag(var[j]),
                                                           angle_index=None if sensor == LIDAR else 1)
                self.X[i], self.P[i] = x_new, P_new
                tr = self.meta[i]
                tr["hits"] += 1
                tr["last"] = self.t
                tr["sensors"].add(sensor)
                tr["strong"] += int(sensor != CAMERA)  # range camera quá thô để tự xác nhận track
                if not tr["confirmed"] and tr["hits"] >= self.confirm_hits and (
                        (tr["strong"] >= 3 and len(tr["sensors"]) >= 2) or tr["strong"] >= 2 * self.confirm_hits):
                    tr["confirmed"] = True
                recs.append((tr["id"], float(d2[i, j]), m, np.asarray(nu_ij, float).copy(), np.sqrt(np.diag(Sij)), x_before))
            if unmatched:  # không tạo track mới từ số đo gần một track sẵn có
                lim = 3.0 * self.gates[sensor] if np.isfinite(self.gates[sensor]) else 25.0
                near = d2[:, unmatched].min(axis=0) < lim
                unmatched = [j for j, nr in zip(unmatched, near) if not nr]
        if not passive:
            for j in unmatched:
                self._spawn(sensor, Zfull[j] if sensor == RADAR else Z[j], ego, var[j])
        return recs

    def fit_score(self) -> float:
        """Trung bình ``min(d2 tới track đã xác nhận gần nhất / dof, 10)`` trên mọi số đo: càng thấp số đo càng
        khớp track (dùng để so các giả thuyết sửa lỗi)."""
        return self._fit[0] / max(self._fit[1], 1)

    # ------------------------------------------------------------------ quản lý và xuất
    def prune(self, t: float) -> None:
        """Bỏ track cũ và gộp track trùng (gọi mỗi bước với thời điểm đã xử lý)."""
        keep = []
        for i, tr in enumerate(self.meta):
            age = t - tr["last"]
            if not tr["confirmed"] and age > 0.7:
                continue
            if tr["confirmed"] and (age > self.max_coast or self.P[i, 0, 0] > 100.0):
                continue
            keep.append(i)
        drop = set()
        for a in range(len(keep)):
            for b in range(a + 1, len(keep)):
                i, j = keep[a], keep[b]
                if i in drop or j in drop:
                    continue
                if np.hypot(*(self.X[i, :2] - self.X[j, :2])) < 2.0 and np.hypot(*(self.X[i, 2:] - self.X[j, 2:])) < 4.0:
                    drop.add(j if self.meta[i]["born"] <= self.meta[j]["born"] else i)
        keep = [i for i in keep if i not in drop]
        if len(keep) != len(self.meta):
            self.X, self.P = self.X[keep], self.P[keep]
            self.meta = [self.meta[i] for i in keep]

    def tracks(self, t: float):
        """Các track đã xác nhận, dự đoán tới thời điểm ``t``: list ``(id, x4, P4)``."""
        idx = [i for i, tr in enumerate(self.meta) if tr["confirmed"]]
        if not idx:
            return []
        F, Q = self._FQ(max(t - self.t, 0.0))
        Xp = self.X[idx] @ F.T
        Pp = F @ self.P[idx] @ F.T + Q
        return [(self.meta[i]["id"], Xp[q], Pp[q]) for q, i in enumerate(idx)]


class ReprocessTracker:
    """Bọc :class:`Tracker` để xử lý số đo đến muộn bằng ``solution.oosm_reprocess`` (bonus B2).

    Giữ lịch sử các lần quét trong ``horizon`` giây gần nhất, mỗi mục kèm bản sao tracker ngay trước khi xử
    lý. Một lần quét cũ hơn thời điểm hiện tại được chèn đúng chỗ và chạy lại thay vì bị bỏ.
    """

    def __init__(self, horizon: float = 1.0, **kw):
        self.inner = Tracker(**kw)
        self.history: list = []
        self.horizon = horizon
        self.n_reprocessed = 0

    @property
    def n_late(self):
        return self.inner.n_late

    def predict(self, t: float) -> None:  # việc dự đoán làm trong update để có snapshot đúng
        return None

    def update(self, sensor, t, z, ego):
        if t < self.inner.t - 1e-9 and self.history and self.history[0][0] <= t:
            self.inner, self.history = sol.oosm_reprocess(self.history, (t, sensor, z, ego))
            self.n_reprocessed += 1
            return []
        self.history.append((t, sensor, z, ego, copy.deepcopy(self.inner)))
        self.history = [h for h in self.history if h[0] >= t - self.horizon]
        self.inner.predict(t)
        return self.inner.update(sensor, t, z, ego)

    def prune(self, t):
        self.inner.prune(t)

    def tracks(self, t):
        return self.inner.tracks(t)

    def fit_score(self):
        return self.inner.fit_score()


# ====================================================================== phụ trợ cho chẩn đoán
def ego_rows(ego, t):
    """Tư thế ego ``[x, y, yaw, vx, vy]`` tại một mảng thời điểm (nội suy mảng odometry ``(N, 6)``)."""
    tt = ego[:, 0]
    yaw = np.interp(t, tt, ego[:, 3])
    v = np.interp(t, tt, ego[:, 4])
    return np.stack([np.interp(t, tt, ego[:, 1]), np.interp(t, tt, ego[:, 2]), yaw, v * np.cos(yaw), v * np.sin(yaw)], axis=1)


def predict_meas_rows(sensor, X, E):
    """Phép đo dự đoán của từng hàng trạng thái ``X[i]`` nhìn từ tư thế ego ``E[i]`` của chính nó."""
    if sensor == LIDAR:
        c, s = np.cos(E[:, 2]), np.sin(E[:, 2])
        dx, dy = X[:, 0] - E[:, 0], X[:, 1] - E[:, 1]
        return np.stack([c * dx + s * dy, -s * dx + c * dy], axis=1)
    m = DIMS[sensor]
    return np.array([sol.h_polar(x, e, m) for x, e in zip(X, E)]).reshape(-1, m)


def time_derivative(sensor, X, t, ego, h: float = 0.1):
    """``(z_hat, g)``: phép đo dự đoán và ``g`` sao cho dữ liệu cũ ``tau`` giây ≈ ``z_hat + tau·g``."""
    z0 = predict_meas_rows(sensor, X, ego_rows(ego, t))
    Xb = X.copy()
    Xb[:, :2] -= h * X[:, 2:4]
    zb = predict_meas_rows(sensor, Xb, ego_rows(ego, t - h))
    g = (zb - z0) / h
    if sensor != LIDAR:
        g[:, 1] = sol.wrap_angle(g[:, 1] * h) / h
    return z0, g


def loo_innovations(meas, fix=None, tau: float = 0.0, lag: float = 0.15, nis_max: float = 60.0):
    """Innovation bỏ-một-cảm-biến: với mỗi cảm biến ``c``, chạy tracker dựng từ hai cảm biến kia và chỉ giám sát
    ``c``. Cảm biến lỗi không kéo track về phía nó, nên cảm biến lành không bị "vạ lây".

    Returns:
        dict ``mã cảm biến -> {t, nu, sd, g, z_hat}`` (đã sắp theo ``t``, bỏ hàng có NIS ≥ ``nis_max``),
        đúng định dạng ``solution.diagnose`` cần.
    """
    out = {}
    for code in (LIDAR, RADAR, CAMERA):
        _, d = run_tracker(Tracker(passive=(code,)), meas, lag=lag + tau, fix=fix)
        m = DIMS[code]
        sel = (d["sensor"] == code) & (d["nis"] < nis_max)
        order = np.argsort(d["t"][sel], kind="stable")
        tt = d["t"][sel][order]
        X = d["x"][sel][order]
        z0, g = time_derivative(code, X, tt, meas["ego"]) if len(tt) else (np.zeros((0, m)), np.zeros((0, m)))
        out[code] = {"t": tt, "nu": d["nu"][sel][order][:, :m], "sd": d["sd"][sel][order][:, :m], "g": g, "z_hat": z0}
    return out


def nis_scan_runner(meas, code: int, onset: float, lag: float = 0.15):
    """Tạo hàm ``run(tau)`` cho ``solution.estimate_time_offset``.

    ``run(tau)`` lùi time stamp của cảm biến ``code`` (sau ``onset``) đi ``tau`` giây, chạy tracker chỉ giám sát
    cảm biến đó (track dựng từ hai cảm biến kia) với bộ đệm ``lag + tau`` và trả NIS/dof của nó sau ``onset``.
    """
    def run(tau: float):
        fix = {code: {"bias": None, "scale": 1.0, "tau": float(tau), "onset": float(onset)}}
        _, d = run_tracker(Tracker(passive=(code,)), meas, lag=lag + float(tau), fix=fix)
        sel = (d["sensor"] == code) & (d["t"] >= onset - float(tau))
        return d["nis"][sel] / DIMS[code]
    return run


def fix_from(dg: dict, prev: dict | None = None, tau: float | None = None) -> dict:
    """Biến một chẩn đoán thành bản sửa ``fix`` cho ``run_tracker`` (cộng dồn lên ``prev`` nếu có).

    Bias: trừ ``bias`` và chia range cho ``scale``; latency: lùi time stamp ``tau`` (mặc định ước lượng của
    chẩn đoán; truyền ``tau`` để dùng giá trị của TODO 5). Dropout không sửa được: trả ``prev``.
    """
    if dg.get("code") is None or dg.get("type") not in ("bias", "latency"):
        return prev or {}
    code = dg["code"]
    fix = {k: dict(v) for k, v in (prev or {}).items()}
    cur = fix.setdefault(code, {"bias": None, "scale": 1.0, "tau": 0.0, "onset": dg["onset"]})
    if dg["type"] == "latency":
        cur["tau"] = cur.get("tau", 0.0) + float(dg["estimate"] if tau is None else tau)
    else:
        b = np.asarray(dg["estimate"]["bias"], float)
        cur["bias"] = b if cur.get("bias") is None else cur["bias"] + b
        cur["scale"] = cur.get("scale", 1.0) * float(dg["estimate"]["scale"])
    cur["onset"] = max(min(cur.get("onset", dg["onset"]), dg["onset"]) - 0.5, 0.0)
    return fix


def run_fixed(meas, dg: dict | None, lag: float = 0.15, refine_tau: bool = True, max_candidates: int = 3):
    """Pipeline đã chốt: thử tối đa ``max_candidates`` giả thuyết bias/latency của chẩn đoán, mỗi giả thuyết chạy
    lại tracker với bản sửa, chọn giả thuyết có ``fit_score`` thấp nhất. Latency dùng τ̂ của TODO 5 khi
    ``refine_tau``. Không có giả thuyết (dropout, không lỗi) thì chạy tracker thường.

    Returns:
        ``(estimates, chosen, info)``: ``chosen`` là giả thuyết được chọn (hoặc ``dg``), ``info`` gồm ``fix``,
        ``tau_hat``, ``fit`` của từng giả thuyết.
    """
    cands = [c for c in ((dg or {}).get("candidates") or []) if c.get("type") in ("bias", "latency")][:max_candidates]
    best = None
    info = {"tried": []}
    for c in cands:
        tau = None
        if c["type"] == "latency" and refine_tau:
            tau = float(sol.estimate_time_offset(nis_scan_runner(meas, c["code"], c["onset"], lag))["tau"])
        fix = fix_from(c, tau=tau)
        trk = Tracker()
        est, _ = run_tracker(trk, meas, lag=lag + fix[c["code"]].get("tau", 0.0), fix=fix)
        fit = trk.fit_score()
        info["tried"].append({"sensor": c["sensor"], "type": c["type"], "fit": fit, "tau_hat": tau})
        if best is None or fit < best[0]:
            best = (fit, est, c, fix, tau)
    if best is None:
        est, _ = run_tracker(Tracker(), meas, lag=lag)
        return est, dg, {**info, "fix": {}, "tau_hat": None}
    _, est, c, fix, tau = best
    return est, c, {**info, "fix": fix, "tau_hat": tau}


# ====================================================================== dự đoán cho mọi track
def predict_tracks(meas: dict, est: dict, road, mode: str = "multi", every: float = 0.5, window: float = 1.0):
    """Dự đoán mọi track đã xác nhận mỗi ``every`` giây cho 6 s tới, bằng hàm của bạn (TODO 6–7).

    Args:
        mode: ``'cv'``, ``'ctrv'`` hoặc ``'multi'``.

    Returns:
        dict ``t_issue (P,)``, ``ids (P, K)``, ``xy (P, K, M, 12, 2)``, ``prob (P, K, M)`` (định dạng
        ``avsim.metrics.score_fusion``).
    """
    dt = meas["dt"]
    N, K = est["ids"].shape
    ks = np.arange(0, N, int(round(every / dt)))
    H = len(sol.HORIZONS)
    nm = 3 if mode == "multi" else 1
    xy = np.full((len(ks), K, nm, H, 2), np.nan)
    prob = np.zeros((len(ks), K, nm))
    ids = np.full((len(ks), K), -1, int)
    w = int(round(window / dt))
    for p, k in enumerate(ks):
        for q in range(K):
            if est["ids"][k, q] < 0 or not np.all(np.isfinite(est["x"][k, q])):
                continue
            x4 = est["x"][k, q]
            ids[p, q] = est["ids"][k, q]
            if mode == "cv":
                xy[p, q, 0] = sol.predict_cv(x4, sol.HORIZONS)
                prob[p, q] = 1.0
            elif mode == "ctrv":
                j0 = max(0, k - w)
                same = est["ids"][j0:k + 1, q] == est["ids"][k, q]
                hist = est["x"][j0:k + 1, q, 2:4][same]
                om = sol.estimate_turn_rate(hist, dt, window=min(window, dt * max(len(hist) - 1, 1)))
                xy[p, q, 0] = sol.predict_ctrv(x4, om, 3.0, sol.HORIZONS)
                prob[p, q] = 1.0
            else:
                modes, pr = sol.predict_multimodal(x4, road, sol.HORIZONS)
                xy[p, q] = modes
                prob[p, q] = pr
    return {"t_issue": ks * dt, "ids": ids, "xy": xy, "prob": prob}
