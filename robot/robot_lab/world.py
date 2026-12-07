"""World mô phỏng 2D: cảm biến và sự thật được trả về ở hai nhánh riêng."""
from __future__ import annotations

import hashlib
import re

import numpy as np


BEACONS = np.array([(0.5, 0.5), (5.0, 0.5), (9.5, 0.5),
                    (9.5, 9.5), (5.0, 9.5), (0.5, 9.5)])
LOOP = np.array([(2.0, 1.2), (8.8, 1.2), (8.8, 8.5), (1.3, 8.5), (1.3, 1.2)])
KINDS = ["cv", "ctrv", "walk_stop", "random_walk"]
ODOM_NOISE = (0.03, 0.03, 0.02)
PEDESTRIAN_RADIUS = 0.25


def wrap(angle):
    """Đưa góc vô hướng hoặc mảng về [-π, π)."""
    return (np.asarray(angle) + np.pi) % (2 * np.pi) - np.pi


def session_tag(code):
    """Chuẩn hoá mã buổi học theo quy tắc seed của Day 25."""
    tag = str(code).strip().upper()
    if not re.fullmatch(r"[A-Z0-9_-]+", tag):
        raise ValueError("Mã buổi học chỉ chứa chữ, số, '-' và '_'")
    return tag


def student_seed(day, student_id, session_code, namespace="AVSIM-LAB"):
    """Lấy 8 byte đầu SHA-256 của namespace, ngày, mã buổi và mã học viên."""
    text = f"{namespace}-D{int(day)}:{session_tag(session_code)}:{str(student_id).strip()}"
    return int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest()[:8], "big")


def odom_cov(ds, dtheta):
    """Hiệp phương sai gia số: phương sai tăng theo quãng đường và góc quay."""
    ks, kt, kst = ODOM_NOISE
    return np.diag([ks**2 * abs(ds), kt**2 * abs(dtheta) + kst**2 * abs(ds)])


def drive_command(pose, wp_idx):
    """Đi theo vòng waypoint trong phòng mô phỏng 2D với tốc độ tối đa 0,5 m/s."""
    delta = LOOP[wp_idx % len(LOOP)] - pose[:2]
    if np.linalg.norm(delta) < 0.3:
        wp_idx += 1
        delta = LOOP[wp_idx % len(LOOP)] - pose[:2]
    err = float(wrap(np.arctan2(delta[1], delta[0]) - pose[2]))
    return (0.5 * max(0.0, np.cos(err)), float(np.clip(2 * err, -1.5, 1.5))), wp_idx


def _reflect(position, velocity):
    """Phản xạ tại tường, giữ tâm người cách tường ít nhất bán kính."""
    position = position.copy()
    velocity = velocity.copy()
    for axis in range(2):
        if position[axis] < 0.35:
            position[axis] = 0.7 - position[axis]
            velocity[axis] = abs(velocity[axis])
        elif position[axis] > 9.65:
            position[axis] = 19.3 - position[axis]
            velocity[axis] = -abs(velocity[axis])
    return position, velocity


MAX_TURN_RATE = 1.5
WALK_ACCEL = 1.5
WALL_MARGIN = 1.2


def _turn_toward(heading, target, max_step):
    """Quay hướng về đích với bước góc tối đa ``max_step`` (rad)."""
    return float(wrap(heading + np.clip(wrap(target - heading), -max_step, max_step)))


def _wall_target(position, heading):
    """Hướng mong muốn khi gần tường: lật thành phần đang lao vào tường."""
    d = np.array([np.cos(heading), np.sin(heading)])
    steer = False
    for axis in range(2):
        if position[axis] < 0.35 + WALL_MARGIN and d[axis] < 0:
            d[axis], steer = -d[axis], True
        elif position[axis] > 9.65 - WALL_MARGIN and d[axis] > 0:
            d[axis], steer = -d[axis], True
    return float(np.arctan2(d[1], d[0])), steer


def _visible(target, people, exclude=None):
    """Kiểm tra tia từ gốc cảm biến có bị đĩa người gần hơn che khuất không."""
    length = float(np.linalg.norm(target))
    if length < 1e-9:
        return False
    direction = target / length
    for j, point in enumerate(people):
        if j == exclude:
            continue
        along = float(point @ direction)
        if 0 < along < length - PEDESTRIAN_RADIUS:
            across = point - along * direction
            if across @ across < PEDESTRIAN_RADIUS**2:
                return False
    return True


def simulate(seed, duration=60.0, fault=None, noise_seed=0, base_offset=None):
    """Sinh mô phỏng 2D tái lập, không để sự thật lọt vào dữ liệu cảm biến.

    ``fault=False`` tắt lỗi; ``None`` chọn đúng một lỗi ẩn theo seed. Lỗi ép
    dùng dict có ``type`` và ``onset``. Timestamp scan bằng thời gian chụp cộng
    offset; chỉ ``truth`` chứa thời gian chụp, quỹ đạo và tham số lỗi. Seed nhiễu
    độc lập với seed kịch bản, nên đổi ``noise_seed`` không đổi chuyển động.

    Detection là tâm cụm nửa hình tròn nhìn thấy, lệch 2R/π về phía cảm biến,
    trong hệ robot. Độ lớn lỗi theo thiết kế lab; tốc độ xuất hiện được nén lại.
    """
    if not np.isfinite(duration) or duration <= 0:
        raise ValueError("Thời lượng phải dương và hữu hạn")
    rng = np.random.default_rng(int(seed))
    noise = np.random.default_rng(np.random.SeedSequence([int(seed), int(noise_seed), 24]))
    nominal_offset = float(rng.uniform(0, 0.2))
    offset = nominal_offset if base_offset is None else float(base_offset)
    if not np.isfinite(offset) or not 0 <= offset <= 0.2:
        raise ValueError("Offset cơ sở phải thuộc [0; 0,2] giây")
    kind = str(rng.choice(["wheel_slip", "gyro_drift", "lidar_jump"]))
    onset = float(rng.uniform(0.3, 0.55) * duration)
    slip_scale = float(rng.uniform(1.08, 1.15))
    if fault is False:
        fault_info = {"type": "none", "onset": None}
    else:
        if fault is not None and not isinstance(fault, dict):
            raise ValueError("Lỗi phải là False, None hoặc dict")
        forced = {} if fault is None else fault
        kind = forced.get("type", kind)
        onset = float(forced.get("onset", onset))
        if kind not in {"wheel_slip", "gyro_drift", "lidar_jump"}:
            raise ValueError("Loại lỗi không hợp lệ")
        if not np.isfinite(onset) or onset < 0:
            raise ValueError("Thời điểm lỗi phải không âm và hữu hạn")
        fault_info = {"type": kind, "onset": onset}
        if kind == "wheel_slip":
            slip_scale = float(forced.get("scale", slip_scale))
            if not 1.08 <= slip_scale <= 1.15:
                raise ValueError("Hệ số trượt phải thuộc [1,08; 1,15]")
            fault_info["scale"] = slip_scale
        elif kind == "gyro_drift":
            fault_info.update(max_bias=0.03, ramp_duration=20.0)
        else:
            fault_info["jump"] = 0.15

    dt = 0.01
    times = np.arange(int(np.floor(duration / dt + 1e-9)) + 1) * dt
    pose = np.empty((len(times), 3))
    pose[0] = (2.0, 1.2, 0.0)
    omega = np.zeros(len(times))
    pedestrians = np.empty((len(times), 4, 4))
    speeds = rng.uniform(1.0, 1.4, 4)
    angles = rng.uniform(-np.pi, np.pi, 4)
    positions = np.array([(3.0, 3.0), (5.0, 5.0), (7.0, 6.0), (4.0, 7.0)])
    positions += rng.uniform(-0.4, 0.4, (4, 2))
    velocities = speeds[:, None] * np.c_[np.cos(angles), np.sin(angles)]
    turn_rate = float(rng.choice([-1.0, 1.0]) * rng.uniform(0.55, 0.75))
    turn_radius = speeds[1] / abs(turn_rate)
    turn_center = np.array([5.0, 5.0]) + rng.uniform(-0.5, 0.5, 2)
    turn_phase = float(angles[1])
    positions[1] = turn_center + turn_radius * np.array([np.cos(turn_phase), np.sin(turn_phase)])
    velocities[1] = turn_radius * turn_rate * np.array([-np.sin(turn_phase), np.cos(turn_phase)])
    walk_speed = float(speeds[2])
    walk_phase = float(rng.uniform(0, 8))
    walk_now = walk_speed if walk_phase < 5 else 0.0
    velocities[2] = walk_now * np.array([np.cos(angles[2]), np.sin(angles[2])])
    next_turn = float(rng.uniform(0.8, 1.6))
    target3 = float(angles[3])
    pedestrians[0] = np.c_[positions, velocities]
    wp = 1
    max_step = MAX_TURN_RATE * dt
    for i, t in enumerate(times[1:], 1):
        (v, w), wp = drive_command(pose[i - 1], wp)
        theta = pose[i - 1, 2]
        pose[i] = pose[i - 1] + (v * dt * np.cos(theta), v * dt * np.sin(theta), w * dt)
        pose[i, 2] = wrap(pose[i, 2])
        omega[i] = w
        # Người 0: vận tốc hằng, chỉ lái mượt khi sắp chạm tường.
        wall, _ = _wall_target(positions[0], angles[0])
        angles[0] = _turn_toward(angles[0], wall, max_step)
        velocities[0] = speeds[0] * np.array([np.cos(angles[0]), np.sin(angles[0])])
        positions[0], velocities[0] = _reflect(positions[0] + dt * velocities[0], velocities[0])
        angles[0] = np.arctan2(velocities[0, 1], velocities[0, 0])
        phase = turn_phase + turn_rate * t
        positions[1] = turn_center + turn_radius * np.array([np.cos(phase), np.sin(phase)])
        velocities[1] = turn_radius * turn_rate * np.array([-np.sin(phase), np.cos(phase)])
        # Người 2: đi 5 s / dừng 3 s, tốc độ tăng giảm với gia tốc giới hạn.
        walking = (t + walk_phase) % 8 < 5
        goal = walk_speed if walking else 0.0
        walk_now += float(np.clip(goal - walk_now, -WALK_ACCEL * dt, WALK_ACCEL * dt))
        wall, _ = _wall_target(positions[2], angles[2])
        angles[2] = _turn_toward(angles[2], wall, max_step)
        velocities[2] = walk_now * np.array([np.cos(angles[2]), np.sin(angles[2])])
        positions[2], velocities[2] = _reflect(positions[2] + dt * velocities[2], velocities[2])
        if walk_now > 0:
            angles[2] = np.arctan2(velocities[2, 1], velocities[2, 0])
        # Người 3: đổi hướng đích ngẫu nhiên, quay về đích với tốc độ quay giới hạn.
        if t >= next_turn:
            target3 = float(wrap(angles[3] + rng.uniform(0.8, 2.6) * rng.choice([-1, 1])))
            next_turn += float(rng.uniform(0.8, 1.6))
        wall, steer = _wall_target(positions[3], angles[3])
        if steer:
            target3 = wall
        angles[3] = _turn_toward(angles[3], target3, max_step)
        velocities[3] = speeds[3] * np.array([np.cos(angles[3]), np.sin(angles[3])])
        positions[3], velocities[3] = _reflect(positions[3] + dt * velocities[3], velocities[3])
        angles[3] = np.arctan2(velocities[3, 1], velocities[3, 0])
        pedestrians[i] = np.c_[positions, velocities]

    gyro_variance = 0.015**2
    gyro_bias = float(rng.uniform(-0.001, 0.001))
    gyro_rate = omega + gyro_bias + noise.normal(0, np.sqrt(gyro_variance), len(times))
    if fault_info["type"] == "gyro_drift":
        gyro_rate += 0.03 * np.clip((times - onset) / 20.0, 0, 1)
    odom = []
    for i in range(2, len(times), 2):
        previous, current = pose[i - 2], pose[i]
        ds = float((current[:2] - previous[:2]) @ np.array([np.cos(previous[2]), np.sin(previous[2])]))
        dtheta = float(wrap(current[2] - previous[2]))
        covariance = odom_cov(ds, dtheta)
        measured = np.array([ds, dtheta]) + noise.normal(size=2) * np.sqrt(np.diag(covariance))
        if fault_info["type"] == "wheel_slip" and times[i] >= onset:
            measured[0] *= slip_scale
        odom.append({"t": float(times[i]), "dt": 0.02, "ds": float(measured[0]),
                     "dtheta": float(measured[1]), "cov": covariance})

    scans = []
    scan_times = times[10::10].copy()
    beacon_cov = np.diag([0.05**2, 0.02**2])
    detection_cov = np.eye(2) * 0.06**2
    for i in range(10, len(times), 10):
        x, y, theta = pose[i]
        c, s = np.cos(theta), np.sin(theta)
        rotation = np.array([[c, -s], [s, c]])
        people_local = (pedestrians[i, :, :2] - [x, y]) @ rotation
        beacon_local = (BEACONS - [x, y]) @ rotation
        ids, measurements, detections = [], [], []
        for j, point in enumerate(beacon_local):
            r = np.linalg.norm(point)
            if 0.1 < r < 8.5 and _visible(point, people_local):
                z = np.array([r, np.arctan2(point[1], point[0])])
                z += noise.normal(size=2) * np.sqrt(np.diag(beacon_cov))
                z[0] = max(0.01, z[0])
                z[1] = wrap(z[1])
                ids.append(j)
                measurements.append(z)
        for j, point in enumerate(people_local):
            r = np.linalg.norm(point)
            if 0.35 < r < 8.0 and _visible(point, people_local, exclude=j):
                centroid = point * (1 - 2 * PEDESTRIAN_RADIUS / (np.pi * r))
                detections.append(centroid + noise.normal(0, 0.06, 2))
        detections = np.asarray(detections, float).reshape(-1, 2)
        if len(detections):
            detections = detections[noise.permutation(len(detections))]
        timestamp = float(times[i] + offset)
        if fault_info["type"] == "lidar_jump" and times[i] >= onset:
            timestamp += 0.15
        scans.append({"t": timestamp, "beacon_ids": np.asarray(ids, int),
                      "z": np.asarray(measurements, float).reshape(-1, 2), "R": beacon_cov.copy(),
                      "detections": detections, "detection_cov": detection_cov.copy()})
    data = {"beacons": BEACONS.copy(), "initial_pose": pose[0].copy(),
            "initial_cov": np.eye(3) * 1e-4, "odom": odom,
            "gyro": {"t": times.copy(), "rate": gyro_rate, "variance": gyro_variance}, "scans": scans}
    truth = {"t": times, "pose": pose, "pedestrians": pedestrians, "kinds": KINDS.copy(),
             "fault": fault_info, "base_offset": offset, "scan_times": scan_times}
    return data, truth


# Port MIT từ AI20K-AV-SIM, tác giả Nguyễn Mậu Dũng.
def hungarian_numpy(cost):
    """Ghép cặp chi phí nhỏ nhất cho ma trận hữu hạn, chỉ dùng NumPy."""
    c = np.asarray(cost, float)
    if c.ndim != 2 or not np.all(np.isfinite(c)):
        raise ValueError("Chi phí phải là ma trận hữu hạn")
    n, m = c.shape
    transposed = n > m
    if transposed:
        c = c.T
        n, m = m, n
    infinity = float("inf")
    u, v = np.zeros(n + 1), np.zeros(m + 1)
    p, way = np.zeros(m + 1, dtype=int), np.zeros(m + 1, dtype=int)
    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = np.full(m + 1, infinity)
        used = np.zeros(m + 1, dtype=bool)
        while True:
            used[j0] = True
            i0 = p[j0]
            free = ~used[1:]
            cur = c[i0 - 1] - u[i0] - v[1:]
            update = free & (cur < minv[1:])
            minv[1:][update] = cur[update]
            way[1:][update] = j0
            candidate = np.where(free, minv[1:], infinity)
            j1 = int(np.argmin(candidate)) + 1
            delta = candidate[j1 - 1]
            for j in range(m + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break
    rows, cols = [], []
    for j in range(1, m + 1):
        if p[j]:
            rows.append(p[j] - 1)
            cols.append(j - 1)
    rows, cols = np.asarray(rows, int), np.asarray(cols, int)
    if transposed:
        rows, cols = cols, rows
    order = np.argsort(rows)
    return rows[order], cols[order]
