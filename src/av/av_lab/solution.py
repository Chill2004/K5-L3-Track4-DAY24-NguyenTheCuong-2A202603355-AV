"""Day 24 · Nhánh AV · Phần bạn tự viết (TODO 1–8 và BONUS).

Mỗi TODO nằm giữa hai dòng ``# BEGIN TODO n`` / ``# END TODO n``. Chỉ sửa phần thân giữa hai dòng
đó; chữ ký hàm, docstring và tên hàm giữ nguyên vì ``scaffold.py``, ``experiments.py`` và bộ test gọi
đúng các tên này.

Quy ước dùng chung:

* trạng thái mục tiêu ``x4 = [x, y, vx, vy]`` trong hệ toạ độ thế giới (mô hình vận tốc không đổi, CV);
* tư thế xe ego ``ego = (ex, ey, eyaw, evx, evy)`` (vị trí, hướng, vận tốc trong hệ thế giới);
* radar đo ``[r, bearing, range_rate]``, camera đo ``[r, bearing]``; bearing đo so với hướng xe ego,
  dương ngược chiều kim đồng hồ, luôn gói về ``[-pi, pi)``;
* dự đoán quỹ đạo cho 12 thời điểm 0.5, 1.0, …, 6.0 s (``HORIZONS``).

Chỉ dùng NumPy (và các hàm tiện ích có sẵn trong ``avsim``).
"""
from __future__ import annotations

import copy
import math

import numpy as np

from avsim.assign import hungarian_numpy
from avsim.metrics import chi2_ppf

__all__ = [
    "HORIZONS", "wrap_angle",
    "cv_transition", "process_noise",
    "h_polar", "H_polar", "joseph_update",
    "nis_statistic", "nis_consistency", "innovation_whiteness",
    "gate_and_associate",
    "estimate_time_offset",
    "predict_cv", "estimate_turn_rate", "predict_ctrv",
    "predict_multimodal", "brier_min_fde",
    "diagnose",
    "ci_fuse", "oosm_reprocess", "cusum",
]

HORIZONS = np.arange(1, 13) * 0.5  # 0.5 … 6.0 s


def wrap_angle(a):
    """Gói góc (rad) về ``[-pi, pi)``; nhận số hoặc mảng."""
    return (np.asarray(a, float) + math.pi) % (2 * math.pi) - math.pi


# =============================================================================== TODO 1
def cv_transition(dt: float) -> np.ndarray:
    """Ma trận chuyển trạng thái F (4×4) của mô hình vận tốc không đổi sau bước ``dt`` giây.

    ``x_{k+1} = F x_k`` với ``x = [x, y, vx, vy]``.
    """
    # BEGIN TODO 1
    return np.array([[1.0, 0.0, dt, 0.0],
                     [0.0, 1.0, 0.0, dt],
                     [0.0, 0.0, 1.0, 0.0],
                     [0.0, 0.0, 0.0, 1.0]])
    # END TODO 1


def process_noise(dt: float, sigma_a: float) -> np.ndarray:
    """Nhiễu quá trình Q (4×4) của mô hình gia tốc trắng rời rạc.

    Gia tốc là nhiễu trắng độ lệch chuẩn ``sigma_a`` (m/s²) trên mỗi trục, giữ không đổi trong bước
    ``dt``. Với ``q = sigma_a²``: khối vị trí ``q dt⁴/4``, khối chéo vị trí–vận tốc ``q dt³/2``,
    khối vận tốc ``q dt²``; hai trục x, y độc lập. Q phải đối xứng và nửa xác định dương.
    """
    # BEGIN TODO 1
    q = float(sigma_a) ** 2
    a, b, c = q * dt**4 / 4.0, q * dt**3 / 2.0, q * dt**2
    Q = np.zeros((4, 4))
    for i in (0, 1):  # trục x (0, 2) và trục y (1, 3) độc lập
        Q[i, i], Q[i, i + 2], Q[i + 2, i], Q[i + 2, i + 2] = a, b, b, c
    return Q
    # END TODO 1


# =============================================================================== TODO 2
def h_polar(x4, ego, m: int = 3) -> np.ndarray:
    """Phép đo dự đoán của radar (``m = 3``) hoặc camera (``m = 2``) cho trạng thái ``x4``.

    Returns:
        ``[r, bearing, range_rate][:m]`` với ``r`` khoảng cách ego–mục tiêu, ``bearing`` góc nhìn so với
        hướng xe ego (đã gói về ``[-pi, pi)``), ``range_rate`` vận tốc tương đối chiếu lên đường ngắm.
    """
    # BEGIN TODO 2
    x, y, vx, vy = (float(v) for v in np.asarray(x4, float)[:4])
    ex, ey, eyaw, evx, evy = (float(v) for v in ego[:5])
    dx, dy = x - ex, y - ey
    r = math.hypot(dx, dy)
    bearing = float(wrap_angle(math.atan2(dy, dx) - eyaw))
    rr = ((vx - evx) * dx + (vy - evy) * dy) / max(r, 1e-9)
    return np.array([r, bearing, rr])[:m]
    # END TODO 2


def H_polar(x4, ego, m: int = 3) -> np.ndarray:
    """Jacobian ``∂h/∂x`` (m×4) của :func:`h_polar` tại ``x4`` (đạo hàm giải tích, không sai phân)."""
    # BEGIN TODO 2
    x, y, vx, vy = (float(v) for v in np.asarray(x4, float)[:4])
    ex, ey, _, evx, evy = (float(v) for v in ego[:5])
    dx, dy = x - ex, y - ey
    r2 = max(dx * dx + dy * dy, 1e-18)
    r = math.sqrt(r2)
    dvx, dvy = vx - evx, vy - evy
    rr = (dvx * dx + dvy * dy) / r
    H = np.array([
        [dx / r, dy / r, 0.0, 0.0],                                        # ∂r
        [-dy / r2, dx / r2, 0.0, 0.0],                                     # ∂bearing
        [dvx / r - rr * dx / r2, dvy / r - rr * dy / r2, dx / r, dy / r],  # ∂range_rate
    ])
    return H[:m]
    # END TODO 2


def joseph_update(x, P, z, z_hat, H, R, angle_index=1):
    """Một bước cập nhật EKF dạng Joseph.

    Args:
        x: Trạng thái trước cập nhật ``(n,)``.
        P: Hiệp phương sai trước cập nhật ``(n, n)``.
        z: Phép đo ``(m,)``.
        z_hat: Phép đo dự đoán ``h(x)`` ``(m,)``.
        H: Jacobian ``(m, n)``.
        R: Hiệp phương sai nhiễu đo ``(m, m)``.
        angle_index: Chỉ số thành phần góc trong phép đo cần gói về ``[-pi, pi)`` (``None`` nếu không có).

    Returns:
        ``(x_new, P_new, nu, S)``: trạng thái và hiệp phương sai sau cập nhật, innovation ``nu = z − z_hat``
        (đã gói góc) và hiệp phương sai innovation ``S = H P Hᵀ + R``. ``P_new`` phải đối xứng.
    """
    # BEGIN TODO 2
    x = np.asarray(x, float)
    P = np.asarray(P, float)
    H = np.asarray(H, float)
    R = np.asarray(R, float)
    nu = np.asarray(z, float) - np.asarray(z_hat, float)
    if angle_index is not None and angle_index < len(nu):
        nu[angle_index] = wrap_angle(nu[angle_index])
    S = H @ P @ H.T + R
    S = 0.5 * (S + S.T)
    K = np.linalg.solve(S, H @ P).T          # K = P Hᵀ S⁻¹ (S, P đối xứng)
    x_new = x + K @ nu
    I_KH = np.eye(len(x)) - K @ H
    P_new = I_KH @ P @ I_KH.T + K @ R @ K.T  # dạng Joseph: luôn đối xứng, nửa xác định dương
    P_new = 0.5 * (P_new + P_new.T)
    return x_new, P_new, nu, S
    # END TODO 2


# =============================================================================== TODO 3
def nis_statistic(nu, S) -> float:
    """Normalised innovation squared ``nuᵀ S⁻¹ nu`` (giải hệ, không nghịch đảo ma trận)."""
    # BEGIN TODO 3
    nu = np.asarray(nu, float).ravel()
    return float(nu @ np.linalg.solve(np.asarray(S, float), nu))
    # END TODO 3


def nis_consistency(nis, dof: int, alpha: float = 0.05) -> dict:
    """Kiểm tra một chuỗi NIS có phù hợp phân phối χ²(``dof``) không.

    Returns:
        dict ``mean`` (trung bình NIS), ``mean_per_dof`` (= mean/dof, kỳ vọng ≈ 1), ``lo``/``hi`` (biên
        hai phía mức ``alpha`` cho MỘT giá trị NIS, ví dụ dof = 2: [0.051, 7.378]), ``frac_inside`` (tỉ lệ
        giá trị nằm trong ``[lo, hi]``, kỳ vọng ≈ 1 − alpha) và ``n``. Bỏ qua giá trị NaN.
    """
    # BEGIN TODO 3
    v = np.asarray(nis, float).ravel()
    v = v[np.isfinite(v)]
    lo, hi = chi2_ppf(alpha / 2.0, dof), chi2_ppf(1.0 - alpha / 2.0, dof)
    n = int(v.size)
    mean = float(v.mean()) if n else float("nan")
    frac = float(((v >= lo) & (v <= hi)).mean()) if n else float("nan")
    return {"mean": mean, "mean_per_dof": mean / dof, "lo": float(lo), "hi": float(hi),
            "frac_inside": frac, "n": n}
    # END TODO 3


def innovation_whiteness(nu, max_lag: int = 20) -> dict:
    """Kiểm tra innovation (chuẩn hoá, một chiều, theo thứ tự thời gian của MỘT track) có trắng không.

    Tự tương quan mẫu chuẩn hoá ``rho[k] = Σ e_t e_{t+k} / Σ e_t²`` (sau khi trừ trung bình) cho
    ``k = 1..max_lag``; với chuỗi trắng dài ``N``, mỗi ``rho[k]`` nằm trong ``±1.96/√N`` với xác suất ≈ 95 %.

    Returns:
        dict ``rho (max_lag,)``, ``bound``, ``n_outside`` (số lag vượt biên), ``white`` (``False`` khi
        ``n_outside >= 4`` trên 20 lag; tổng quát: ``n_outside >= ceil(0.2 · max_lag)``).
    """
    # BEGIN TODO 3
    e = np.asarray(nu, float).ravel()
    e = e[np.isfinite(e)]
    N = e.size
    e = e - e.mean() if N else e
    denom = float(e @ e)
    rho = np.zeros(max_lag)
    for k in range(1, max_lag + 1):
        if k < N and denom > 0:
            rho[k - 1] = float(e[:-k] @ e[k:]) / denom
    bound = 1.96 / math.sqrt(N) if N else float("inf")
    n_outside = int(np.sum(np.abs(rho) > bound))
    return {"rho": rho, "bound": bound, "n_outside": n_outside,
            "white": bool(n_outside < math.ceil(0.2 * max_lag))}
    # END TODO 3


# =============================================================================== TODO 4
def gate_and_associate(cost, gate: float):
    """Gating χ² rồi ghép tối ưu (Hungarian) giữa track và phép đo.

    Args:
        cost: ``(n_tracks, n_meas)`` khoảng cách Mahalanobis bình phương (có thể chứa ``inf``).
        gate: Ngưỡng chấp nhận, ví dụ ``chi2_ppf(0.99, m)`` (9.21 với m = 2, 11.34 với m = 3).

    Returns:
        ``(pairs, unmatched_tracks, unmatched_meas)``: ``pairs`` là list ``(i_track, j_meas)``, chỉ gồm cặp
        có ``cost <= gate``; một cặp bị loại vì gate thì cả hai phía đều thành "chưa ghép". Ma trận có thể
        không vuông hoặc rỗng. Dùng ``avsim.assign.hungarian_numpy`` (không cần SciPy).
    """
    # BEGIN TODO 4
    C = np.asarray(cost, float)
    n, m = C.shape
    if n == 0 or m == 0:
        return [], list(range(n)), list(range(m))
    inside = np.isfinite(C) & (C <= gate)
    # Cặp ngoài gate nhận chi phí rất lớn: Hungarian ưu tiên tối đa số cặp trong gate,
    # rồi mới tối thiểu tổng chi phí; sau đó lọc bỏ mọi cặp ngoài gate.
    big = 1e6 * (1.0 + float(np.max(C[inside])) if inside.any() else 1.0)
    rows, cols = hungarian_numpy(np.where(inside, C, big))
    pairs = [(int(i), int(j)) for i, j in zip(rows, cols) if inside[i, j]]
    used_t = {i for i, _ in pairs}
    used_m = {j for _, j in pairs}
    return (pairs, [i for i in range(n) if i not in used_t], [j for j in range(m) if j not in used_m])
    # END TODO 4


# =============================================================================== TODO 5
def estimate_time_offset(run, taus=None) -> dict:
    """Ước lượng độ trễ thêm ``tau`` (s) của một cảm biến bằng cách quét NIS.

    Args:
        run: Hàm ``run(tau) -> array`` trả về các giá trị NIS/dof của cảm biến cần kiểm tra (được giám sát
            thụ động, không kéo track) sau khi đã trừ ``tau`` khỏi time stamp của nó. ``scaffold.nis_scan_runner``
            tạo sẵn hàm này từ dữ liệu.
        taus: Các giá trị thử (s); mặc định 0, 0.05, …, 0.6.

    Returns:
        dict ``tau`` (ước lượng), ``taus`` và ``score`` (thống kê đã dùng cho từng ``tau``).

    Ý tưởng: dữ liệu cũ nhưng mang time stamp hiện tại làm mục tiêu trông như ở vị trí cũ, nên NIS lớn;
    trừ đúng ``tau`` thì innovation nhỏ nhất. Chọn ``tau`` cực tiểu hoá thống kê, rồi tinh chỉnh bằng
    parabol qua ba điểm quanh cực tiểu.
    """
    # BEGIN TODO 5
    if taus is None:
        taus = np.round(np.arange(13) * 0.05, 10)
    taus = np.asarray(taus, float)
    score = []
    for tau in taus:
        v = np.asarray(run(float(tau)), float)
        v = v[np.isfinite(v)]
        score.append(float(np.mean(v)) if v.size else float("inf"))
    score = np.asarray(score)
    i = int(np.argmin(score))
    tau_hat = float(taus[i])
    if 0 < i < len(taus) - 1 and np.isfinite(score[i - 1:i + 2]).all():
        # Đỉnh parabol qua ba điểm (x0, y0), (x1, y1), (x2, y2).
        x0, x1, x2 = taus[i - 1:i + 2]
        y0, y1, y2 = score[i - 1:i + 2]
        den = (x0 - x1) * (x0 - x2) * (x1 - x2)
        A = (x2 * (y1 - y0) + x1 * (y0 - y2) + x0 * (y2 - y1)) / den
        B = (x2**2 * (y0 - y1) + x1**2 * (y2 - y0) + x0**2 * (y1 - y2)) / den
        if A > 0:
            tau_hat = float(np.clip(-B / (2 * A), x0, x2))
    return {"tau": tau_hat, "taus": taus, "score": score}
    # END TODO 5


# =============================================================================== TODO 6
def predict_cv(x4, times=HORIZONS) -> np.ndarray:
    """Dự đoán vận tốc không đổi: vị trí ``(H, 2)`` tại các thời điểm ``times``."""
    # BEGIN TODO 6
    x4 = np.asarray(x4, float)
    t = np.asarray(times, float)[:, None]
    return x4[None, :2] + t * x4[None, 2:4]
    # END TODO 6


def estimate_turn_rate(vel_hist, dt: float, window: float = 1.0) -> float:
    """Tốc độ quay ω (rad/s) từ lịch sử vận tốc ``(n, 2)`` cách nhau ``dt`` giây.

    Lấy thay đổi hướng (đã gói góc) giữa mẫu cuối và mẫu cách đó ``window`` giây, chia cho thời gian.
    Trả 0 khi lịch sử quá ngắn hoặc một trong hai tốc độ < 1 m/s (hướng không xác định).
    """
    # BEGIN TODO 6
    v = np.asarray(vel_hist, float).reshape(-1, 2)
    n = int(round(window / dt))
    if n < 1 or len(v) < n + 1:
        return 0.0
    a, b = v[-1 - n], v[-1]
    if np.hypot(*a) < 1.0 or np.hypot(*b) < 1.0:
        return 0.0
    dth = float(wrap_angle(math.atan2(b[1], b[0]) - math.atan2(a[1], a[0])))
    return dth / (n * dt)
    # END TODO 6


def predict_ctrv(x4, omega: float, tau: float = 3.0, times=HORIZONS) -> np.ndarray:
    """Dự đoán tốc độ quay và vận tốc không đổi (CTRV), ω giảm dần với hằng số thời gian ``tau``.

    Hướng ``yaw(t) = yaw0 + ω·tau·(1 − e^{−t/tau})`` (``tau = inf`` là CTRV sách giáo khoa), tốc độ giữ
    nguyên; tích phân số bước 0.05 s (điểm giữa). Với ω = 0 kết quả trùng :func:`predict_cv`.

    Returns:
        ``(H, 2)`` vị trí.
    """
    # BEGIN TODO 6
    x4 = np.asarray(x4, float)
    speed = math.hypot(x4[2], x4[3])
    yaw0 = math.atan2(x4[3], x4[2])
    out = []
    for T in np.asarray(times, float):
        n = max(1, int(math.ceil(T / 0.05 - 1e-9)))
        h = T / n
        tm = (np.arange(n) + 0.5) * h                      # điểm giữa mỗi bước
        if math.isinf(tau):
            yaw = yaw0 + omega * tm
        else:
            yaw = yaw0 + omega * tau * (1.0 - np.exp(-tm / tau))
        out.append([x4[0] + speed * h * np.cos(yaw).sum(), x4[1] + speed * h * np.sin(yaw).sum()])
    return np.asarray(out, float).reshape(-1, 2)
    # END TODO 6


# =============================================================================== TODO 7
def predict_multimodal(x4, road, times=HORIZONS, t_change: float = 3.5, prior=(0.8, 0.1, 0.1),
                       v_lat: float = 0.6, sigma_vd: float = 0.4):
    """Ba mode bám làn: giữ làn, đổi sang làn trái, đổi sang làn phải.

    Chiếu ``x4`` lên đường (``road.project`` → ``s, d, ryaw``), tách vận tốc dọc ``vs`` và ngang ``vd``.
    Mỗi mode đi dọc đường với ``s + vs·t`` và dịch ngang theo đa thức bậc 5 (smoothstep
    ``u³(10 − 15u + 6u²)``, ``u = min(t/T, 1)``) từ ``d`` hiện tại tới tâm làn đích:

    * mode 0 giữ làn: tâm làn hiện tại, ``T = 2`` s;
    * mode 1 đổi trái (làn chỉ số lớn hơn, ``d`` dương hơn), ``T = t_change``;
    * mode 2 đổi phải, ``T = t_change``.

    Xác suất: ``prior`` nhân với hợp lý Gauss của ``vd`` (trung bình 0, ``+v_lat``, ``−v_lat``; độ lệch
    ``sigma_vd``), rồi chuẩn hoá. Làn không tồn tại có xác suất 0 (mode đó trùng mode giữ làn).

    Returns:
        ``(modes (3, H, 2), prob (3,))`` với ``prob.sum() == 1``.
    """
    # BEGIN TODO 7
    x4 = np.asarray(x4, float)
    t = np.asarray(times, float)
    s0, d0, ryaw = road.project(x4[0], x4[1])
    c, sn = math.cos(ryaw), math.sin(ryaw)
    vs = x4[2] * c + x4[3] * sn       # vận tốc dọc đường
    vd = -x4[2] * sn + x4[3] * c      # vận tốc ngang (dương sang trái)
    lane = int(road.lane_index(d0))
    targets = (lane, lane + 1, lane - 1)
    durations = (2.0, t_change, t_change)
    means = (0.0, v_lat, -v_lat)
    s_t = s0 + vs * t
    modes = np.zeros((3, len(t), 2))
    logw = np.full(3, -np.inf)
    for k in range(3):
        exists = 0 <= targets[k] < road.lanes
        tgt = targets[k] if exists else lane
        T = durations[k] if exists else durations[0]
        u = np.minimum(t / T, 1.0)
        blend = u**3 * (10 - 15 * u + 6 * u**2)
        d_t = d0 + (float(road.lane_d(tgt)) - d0) * blend
        x, y, _ = road.to_xy(s_t, d_t)
        modes[k] = np.stack([x, y], axis=1)
        if exists and prior[k] > 0:
            logw[k] = math.log(prior[k]) - 0.5 * ((vd - means[k]) / sigma_vd) ** 2
    if not np.isfinite(logw).any():
        logw[0] = 0.0
    w = np.exp(logw - logw.max())     # tính trong log để tránh tràn số dưới
    prob = w / w.sum()
    return modes, prob
    # END TODO 7


def brier_min_fde(modes, prob, gt) -> dict:
    """minFDE và brier-minFDE của một dự đoán đa mode.

    Args:
        modes: ``(M, H, 2)``.
        prob: ``(M,)`` xác suất các mode.
        gt: ``(H, 2)`` quỹ đạo thật.

    Returns:
        dict ``min_fde`` (sai số điểm cuối nhỏ nhất qua các mode), ``best`` (chỉ số mode đó) và
        ``brier_min_fde = min_fde + (1 − p_best)²``. Đổi xác suất thì brier đổi, minFDE không đổi.
    """
    # BEGIN TODO 7
    modes = np.asarray(modes, float)
    prob = np.asarray(prob, float)
    gt = np.asarray(gt, float)
    fde = np.linalg.norm(modes[:, -1, :] - gt[None, -1, :], axis=1)
    best = int(np.argmin(fde))
    min_fde = float(fde[best])
    return {"min_fde": min_fde, "best": best, "brier_min_fde": min_fde + (1.0 - float(prob[best])) ** 2}
    # END TODO 7


# =============================================================================== TODO 8
def diagnose(meas: dict, rows: dict) -> dict:
    """Tìm cảm biến lỗi, loại lỗi và thời điểm bắt đầu.

    Args:
        meas: Luồng đo (``t``, ``sensor`` …) từ ``Scenario.measurements()``.
        rows: Innovation "bỏ-một-cảm-biến" (leave-one-out) theo mã cảm biến 0/1/2, do
            ``scaffold.loo_innovations`` tạo: mỗi phần tử là dict ``t (n,)`` (đã sắp xếp), ``nu (n, m)``
            innovation thô, ``sd (n, m)`` độ lệch chuẩn dự đoán, ``g (n, m)`` đạo hàm theo thời gian của
            phép đo dự đoán (dữ liệu cũ ``tau`` giây ≈ ``z_hat + tau·g``), ``z_hat (n, m)``.

    Returns:
        dict ``sensor`` (``'lidar' | 'radar' | 'camera'``), ``type`` (``'bias' | 'latency' | 'dropout'``),
        ``onset`` (s), ``score`` (> 1 là có lỗi), ``code`` (0/1/2), ``estimate`` (bias: dict ``bias (3,)``
        + ``scale``; latency: ``tau`` giây; dropout: ``None``) và ``candidates`` (mọi giả thuyết vượt ngưỡng,
        điểm giảm dần).

    Gợi ý thuật toán:

    1. dropout: khoảng trống > 1 s giữa hai time stamp liên tiếp của một cảm biến;
    2. với từng cảm biến, chuẩn hoá ``nn = nu/sd`` và ``gn = g/sd``; với mỗi onset ứng viên ``i`` (dùng
       tổng tích luỹ ngược) tính thống kê GLR "bias" ``|Σ nn|²/n`` và "latency" ``(Σ gn·nn)²/Σ|gn|²``
       (chỉ khi ``tau = Σ gn·nn / Σ|gn|²`` nằm trong (0.1, 1) s); chia cho ngưỡng báo động giả để được
       ``score``; lấy giả thuyết điểm cao nhất.
    """
    # BEGIN TODO 8
    names = ("lidar", "radar", "camera")
    GAP_S = 1.0          # dropout: khoảng trống > 1 s (seed tuning sạch: tối đa 0,3 s)
    THR_BIAS = 150.0     # ngưỡng báo động giả của GLR bias (max seed tuning sạch ≈ 86)
    THR_LAT = 150.0      # cùng thang với bias để so trực tiếp hai giả thuyết
    MIN_SIDE = 30        # số mẫu tối thiểu ở mỗi phía của onset ứng viên
    cands = []

    # 1. dropout: khoảng trống lớn giữa hai time stamp liên tiếp của cùng một cảm biến
    t_all, s_all = np.asarray(meas["t"], float), np.asarray(meas["sensor"])
    for code in range(3):
        tt = np.unique(t_all[s_all == code])
        if len(tt) < 2:
            continue
        gaps = np.diff(tt)
        big = np.flatnonzero(gaps > GAP_S)
        if len(big):
            first = int(big[0])
            cands.append({"sensor": names[code], "type": "dropout", "onset": float(tt[first]),
                          "score": float(gaps.max() / GAP_S), "code": code, "estimate": None})

    # 2. bias / latency: GLR trên innovation chuẩn hoá của cảm biến được giám sát thụ động
    for code, d in (rows or {}).items():
        code = int(code)
        nu, sd, g, t = (np.asarray(d[k], float) for k in ("nu", "sd", "g", "t"))
        if nu.ndim != 2 or len(t) < 2 * MIN_SIDE:
            continue
        ok = np.isfinite(nu).all(1) & np.isfinite(sd).all(1) & np.isfinite(g).all(1) & (sd > 0).all(1)
        nu, sd, g, t = nu[ok], sd[ok], g[ok], t[ok]
        zh = np.asarray(d.get("z_hat", np.full_like(np.asarray(d["nu"], float), np.nan)), float)[ok]
        N = len(t)
        if N < 2 * MIN_SIDE:
            continue
        nn, gn = nu / sd, g / sd
        rsum = lambda a: np.cumsum(a[::-1], axis=0)[::-1]      # tổng tích luỹ ngược: Σ_{k≥i}
        cnt = (N - np.arange(N)).astype(float)
        Sn = rsum(nn)
        Sgn = rsum((gn * nn).sum(1))
        Sgg = rsum((gn ** 2).sum(1))
        idx = np.arange(MIN_SIDE, N - MIN_SIDE)

        glr_b = (Sn[idx] ** 2).sum(1) / cnt[idx]               # |Σ nn|² / n
        ib = int(idx[np.argmax(glr_b)])
        sb = float(glr_b.max()) / THR_BIAS
        if sb > 1:
            after, before = slice(ib, N), slice(0, ib)
            bias = np.zeros(3)
            m = nu.shape[1]
            dmean = nu[after].mean(0) - nu[before].mean(0)     # dịch chuyển trung bình innovation
            bias[:m] = dmean
            scale = 1.0
            if code != 0 and np.isfinite(zh[:, 0]).all() and (zh[:, 0] > 1).all():
                # range: chọn giữa lệch cộng (bias) và lệch nhân (scale) theo phương sai dư
                rel = nu[:, 0] / zh[:, 0]
                s_rel = rel[after].mean() - rel[before].mean()
                res_add = np.var(nu[after, 0] - dmean[0])
                res_mul = np.var(nu[after, 0] - s_rel * zh[after, 0])
                if res_mul < res_add:
                    scale, bias[0] = 1.0 + float(s_rel), 0.0
            cands.append({"sensor": names[code], "type": "bias", "onset": float(t[ib]), "score": sb,
                          "code": code, "estimate": {"bias": bias, "scale": scale}})

        valid = Sgg[idx] > 0
        tau = np.where(valid, Sgn[idx] / np.where(valid, Sgg[idx], 1.0), 0.0)
        glr_l = np.where(valid & (tau > 0.1) & (tau < 1.0), Sgn[idx] ** 2 / np.where(valid, Sgg[idx], 1.0), 0.0)
        il = int(np.argmax(glr_l))
        sl = float(glr_l[il]) / THR_LAT
        if sl > 1:
            cands.append({"sensor": names[code], "type": "latency", "onset": float(t[idx[il]]), "score": sl,
                          "code": code, "estimate": float(tau[il])})

    cands.sort(key=lambda c: -c["score"])
    if not cands:
        return {"sensor": None, "type": None, "onset": None, "score": 0, "code": None, "estimate": None,
                "candidates": []}
    return {**cands[0], "candidates": cands}
    # END TODO 8


# =============================================================================== BONUS
def ci_fuse(xa, Pa, xb, Pb, n_grid: int = 101):
    """Covariance intersection (B1): hợp nhất hai ước lượng có tương quan chưa biết.

    ``P⁻¹ = ω Pa⁻¹ + (1 − ω) Pb⁻¹``, ``x = P (ω Pa⁻¹ xa + (1 − ω) Pb⁻¹ xb)``, chọn ``ω ∈ [0, 1]`` cực tiểu
    ``trace(P)`` (lưới ``n_grid`` điểm).

    Returns:
        ``(x, P, omega)``.
    """
    # BEGIN BONUS
    xa, xb = np.asarray(xa, float), np.asarray(xb, float)
    Ia, Ib = np.linalg.inv(np.asarray(Pa, float)), np.linalg.inv(np.asarray(Pb, float))
    best = None
    for w in np.linspace(0.0, 1.0, n_grid):
        info = w * Ia + (1.0 - w) * Ib            # P⁻¹ là tổ hợp lồi của hai ma trận thông tin
        P = np.linalg.inv(info)
        tr = float(np.trace(P))
        if best is None or tr < best[0]:
            best = (tr, float(w), P, info)
    _, w, P, info = best
    x = np.linalg.solve(info, w * Ia @ xa + (1.0 - w) * Ib @ xb)
    P = 0.5 * (P + P.T)
    return x, P, w
    # END BONUS


def oosm_reprocess(history: list, scan: tuple):
    """Xử lý phép đo đến muộn (B2) bằng cách sắp xếp lại và chạy lại.

    Args:
        history: List các mục ``(t, sensor, z, ego, snapshot)`` đã xử lý, tăng dần theo ``t``;
            ``snapshot`` là bản sao tracker NGAY TRƯỚC khi xử lý mục đó.
        scan: ``(t, sensor, z, ego)`` của phép đo đến muộn (``t`` nhỏ hơn thời điểm hiện tại của tracker).

    Returns:
        ``(tracker, new_history)``: tracker sau khi đã chạy lại từ snapshot trước ``t`` với ``scan`` chèn
        đúng thứ tự, và lịch sử mới (snapshot được tạo lại cho các mục đã chạy lại). Dùng
        ``copy.deepcopy`` để sao tracker; mỗi mục chạy bằng ``tracker.predict(t)`` rồi
        ``tracker.update(sensor, t, z, ego)``.
    """
    # BEGIN BONUS
    t_late, sensor, z, ego = scan[:4]
    # vị trí chèn: mục đầu tiên có thời điểm muộn hơn scan đến muộn
    k = next((i for i, h in enumerate(history) if h[0] > t_late), None)
    if k is None:
        raise ValueError("scan không đến muộn: không có mục nào trong lịch sử sau thời điểm của nó")
    tracker = copy.deepcopy(history[k][4])        # trạng thái NGAY TRƯỚC mục k
    replay = [(t_late, sensor, z, ego)] + [h[:4] for h in history[k:]]
    new_history = list(history[:k])
    for t, s, zz, e in replay:
        snap = copy.deepcopy(tracker)             # snapshot mới cho từng mục được chạy lại
        tracker.predict(t)
        tracker.update(s, t, zz, e)
        new_history.append((t, s, zz, e, snap))
    return tracker, new_history
    # END BONUS


def cusum(s, nu: float = 1.5, h: float = 4.5):
    """CUSUM một phía (B3): ``g_k = max(0, g_{k-1} + s_k − nu)``, báo động khi ``g_k > h``.

    Args:
        s: Chuỗi thống kê (ví dụ NIS/dof theo thời gian).
        nu: Độ trôi cho phép (lớn hơn trung bình lúc bình thường, ≈ 1).
        h: Ngưỡng báo động (≈ 4–5).

    Returns:
        ``(g (n,), alarm_index)``; ``alarm_index`` là ``None`` nếu không báo động.
    """
    # BEGIN BONUS
    s = np.asarray(s, float).ravel()
    g = np.zeros(len(s))
    alarm = None
    acc = 0.0
    for k, v in enumerate(s):
        acc = max(0.0, acc + v - nu)              # chỉ tích luỹ phần vượt độ trôi cho phép
        g[k] = acc
        if alarm is None and acc > h:
            alarm = k
    return g, alarm
    # END BONUS
