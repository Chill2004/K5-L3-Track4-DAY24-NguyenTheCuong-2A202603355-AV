"""Thí nghiệm và chấm điểm khoá của mô phỏng 2D; HOTA port từ Track 4 mot_metrics."""
from __future__ import annotations

import numpy as np
from .world import hungarian_numpy as linear_sum_assignment

EPS = np.finfo(float).eps


def _dist(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    if len(a) == 0 or len(b) == 0:
        return np.zeros((len(a), len(b)))
    return np.linalg.norm(a[:, None, :] - b[None, :, :], axis=2)


def _ids(frames):
    g = sorted({int(i) for gt, _ in frames for i in gt[0]})
    h = sorted({int(i) for _, hy in frames for i in hy[0]})
    return {v: k for k, v in enumerate(g)}, {v: k for k, v in enumerate(h)}


def clear_mot(frames, thr: float = 0.5) -> dict:
    fn = fp = idsw = n_gt = matches = 0
    dsum = 0.0
    last: dict[int, int] = {}  # gt id -> hyp id of its last-ever match (for IDSW)
    prev: dict[int, int] = {}  # gt id -> hyp id matched in the previous frame (for preference)
    for (gid, gxy), (hid, hxy) in frames:
        gid, hid = [int(i) for i in gid], [int(i) for i in hid]
        d = _dist(np.asarray(gxy).reshape(-1, 2), np.asarray(hxy).reshape(-1, 2))
        n_gt += len(gid)
        pairs = []
        free_g, free_h = set(range(len(gid))), set(range(len(hid)))
        for i, g in enumerate(gid):  # keep valid correspondences from the previous frame
            if g in prev and prev[g] in hid:
                j = hid.index(prev[g])
                if j in free_h and d[i, j] < thr:
                    pairs.append((i, j)); free_g.discard(i); free_h.discard(j)
        fg, fh = sorted(free_g), sorted(free_h)
        if fg and fh:
            sub = d[np.ix_(fg, fh)]
            r, c = linear_sum_assignment(np.where(sub < thr, sub, 1e6))
            pairs += [(fg[a], fh[b]) for a, b in zip(r, c) if sub[a, b] < thr]
        prev = {}
        for i, j in pairs:
            g, h = gid[i], hid[j]
            if g in last and last[g] != h:
                idsw += 1
            last[g] = prev[g] = h
            dsum += d[i, j]
        matches += len(pairs)
        fn += len(gid) - len(pairs)
        fp += len(hid) - len(pairs)
    return {"MOTA": 1.0 - (fn + fp + idsw) / max(1, n_gt), "MOTP_m": dsum / max(1, matches),
            "FN": fn, "FP": fp, "IDSW": idsw, "num_gt": n_gt, "matches": matches}


def idf1(frames, thr: float = 0.5) -> dict:
    gmap, hmap = _ids(frames)
    co = np.zeros((len(gmap), len(hmap)))
    n_g = n_h = 0
    for (gid, gxy), (hid, hxy) in frames:
        d = _dist(np.asarray(gxy).reshape(-1, 2), np.asarray(hxy).reshape(-1, 2))
        n_g += len(gid); n_h += len(hid)
        for i, j in zip(*np.nonzero(d < thr)):
            co[gmap[int(gid[i])], hmap[int(hid[j])]] += 1
    idtp = 0.0
    if co.size:
        r, c = linear_sum_assignment(-co)
        idtp = float(co[r, c].sum())
    return {"IDF1": 2 * idtp / max(1, n_g + n_h), "IDP": idtp / max(1, n_h),
            "IDR": idtp / max(1, n_g), "IDTP": idtp}


def hota(frames, thr: float = 0.5, alphas=None) -> dict:
    gmap, hmap = _ids(frames)
    alphas = np.arange(0.05, 0.99, 0.05) if alphas is None else np.asarray(alphas, float)
    sims, gidx, hidx = [], [], []
    pot = np.zeros((len(gmap), len(hmap)))
    gcnt, hcnt = np.zeros((len(gmap), 1)), np.zeros((1, len(hmap)))
    for (gid, gxy), (hid, hxy) in frames:
        s = np.maximum(0.0, 1.0 - _dist(np.asarray(gxy).reshape(-1, 2),
                                        np.asarray(hxy).reshape(-1, 2)) / thr)
        gi = np.array([gmap[int(i)] for i in gid], int)
        hi = np.array([hmap[int(i)] for i in hid], int)
        sims.append(s); gidx.append(gi); hidx.append(hi)
        denom = s.sum(0)[None, :] + s.sum(1)[:, None] - s
        iou = np.zeros_like(s)
        m = denom > 0 + EPS
        iou[m] = s[m] / denom[m]
        pot[gi[:, None], hi[None, :]] += iou
        gcnt[gi, 0] += 1
        hcnt[0, hi] += 1
    align = pot / np.maximum(gcnt + hcnt - pot, EPS)
    tp, fn, fp, loc = (np.zeros(len(alphas)) for _ in range(4))
    mcnt = [np.zeros_like(pot) for _ in alphas]
    for s, gi, hi in zip(sims, gidx, hidx):
        if len(gi) == 0 or len(hi) == 0:
            fn += len(gi); fp += len(hi)
            continue
        r, c = linear_sum_assignment(-(align[gi[:, None], hi[None, :]] * s))
        for a, al in enumerate(alphas):
            ok = s[r, c] >= al - EPS
            rr, cc = r[ok], c[ok]
            tp[a] += len(rr); fn[a] += len(gi) - len(rr); fp[a] += len(hi) - len(rr)
            loc[a] += s[rr, cc].sum()
            mcnt[a][gi[rr], hi[cc]] += 1
    assa = np.zeros(len(alphas))
    for a in range(len(alphas)):
        ass = mcnt[a] / np.maximum(1, gcnt + hcnt - mcnt[a])
        assa[a] = (mcnt[a] * ass).sum() / max(1.0, tp[a])
    deta = tp / np.maximum(1, tp + fn + fp)
    h = np.sqrt(deta * assa)
    return {"HOTA": float(h.mean()), "DetA": float(deta.mean()), "AssA": float(assa.mean()),
            "LocA": float((loc / np.maximum(1e-10, tp)).mean()),
            "per_alpha": {"alpha": alphas.tolist(), "HOTA": h.tolist(), "DetA": deta.tolist(),
                          "AssA": assa.tolist(), "LocA": (loc / np.maximum(1e-10, tp)).tolist()}}


def evaluate(frames, thr: float = 0.5) -> dict:
    return {**clear_mot(frames, thr), **idf1(frames, thr), **hota(frames, thr), "thr_m": thr}

from functools import lru_cache
from . import solution as S
from .world import simulate, wrap, hungarian_numpy
from .scaffold import Tracker

OFFSETS = (0.0, 0.05, 0.1, 0.15, 0.2)
POSE_MODES = ('nearest', 'interpolated', 'compensated')
FAULTS = (False, {'type': 'wheel_slip', 'onset': 25.0},
          {'type': 'gyro_drift', 'onset': 25.0}, {'type': 'lidar_jump', 'onset': 25.0})
MODELS = ('cv', 'ctrv', 'static')
HORIZONS = (1.0, 2.0, 3.0)
SIGMAS = (0.5, 1.0, 2.0, 4.0)
METHODS = ('window', 'cusum')


def protective_distance(C=0.1):
    """Khoảng cách bảo vệ minh hoạ trong mô phỏng 2D, không chứng nhận an toàn."""
    return 1.6 * (0.15 + 0.5) + 0.5 * 0.15 + 0.5**2 / 2 + C + 0.2 + 0.05


def predictive_distance(x, P, robot_pose, C=0.1):
    """Thay quãng tiếp cận bằng CV và bất định 3σ dọc đường nối người–robot."""
    x, P = np.asarray(x, float), np.asarray(P, float)
    d = x[:2] - np.asarray(robot_pose)[:2]
    line = d / max(np.linalg.norm(d), 1e-9)
    tau = 0.65
    A = np.array([[1, 0, tau, 0], [0, 1, 0, tau]])
    sigma = np.sqrt(max(0., float(line @ A @ P @ A.T @ line)))
    approach = max(0., -float(line @ x[2:]) * tau)
    return approach + 0.075 + 0.125 + C + 3 * sigma + 0.05


@lru_cache(maxsize=36)
def dataset(seed, split='eval', index=0, noise_seed=0, offset=None):
    """Seed tuning có lỗi công khai; dữ liệu eval chỉ chấm bằng truth tách riêng."""
    return simulate(int(seed), fault=FAULTS[index] if split == 'tuning' else None,
                    noise_seed=noise_seed, base_offset=offset)


def localize(data, mode='compensated', use_gyro=True, tau=None):
    """EKF theo thời gian số đo; chia gia số odometry tại scan, không gọi predict lùi."""
    if mode not in POSE_MODES:
        raise ValueError('Chế độ pose không hợp lệ trong mô phỏng 2D')
    tau = S.estimate_time_offset(data) if tau is None and mode == 'compensated' else float(tau or 0.)
    odom = S.fuse_gyro(data['odom'], data['gyro'], use_gyro=use_gyro)
    times = np.array([0.] + [o['t'] for o in odom])
    scans = []
    dropped = 0
    for j, scan in enumerate(data['scans']):
        t = float(scan['t']) - tau
        if mode == 'nearest':
            t = float(times[np.argmin(abs(times - t))])
        if t < 0 or t > times[-1]:
            dropped += 1
            continue
        scans.append((t, j, scan))
    scans.sort(key=lambda s: (s[0], s[1]))
    x, P = data['initial_pose'].copy(), data['initial_cov'].copy()
    poses, covs, nus, nises, scan_t, scan_pose = [x.copy()], [P.copy()], [], [], [], {}
    j = 0
    for o in odom:
        start = o['t'] - o['dt']
        cursor = start
        while j < len(scans) and scans[j][0] <= o['t'] + 1e-10:
            st, si, scan = scans[j]
            if st + 1e-9 < cursor:
                dropped += 1
                j += 1
                continue
            fraction = max(0., (st - cursor) / o['dt'])
            if fraction:
                x, P = S.ekf_predict(x, P, o['ds'] * fraction, o['dtheta'] * fraction, o['cov'] * fraction)
            cursor = st
            for bid, z in zip(scan['beacon_ids'], scan['z']):
                x, P, nu, innovation_cov = S.beacon_update(x, P, z, data['beacons'][int(bid)], scan['R'])
                nus.append(nu / np.sqrt(np.diag(innovation_cov)))
                nises.append(S.nis_statistic(nu, innovation_cov))
                scan_t.append(st)
            scan_pose[si] = (st, x.copy(), P.copy())
            j += 1
        fraction = max(0., (o['t'] - cursor) / o['dt'])
        if fraction:
            x, P = S.ekf_predict(x, P, o['ds'] * fraction, o['dtheta'] * fraction, o['cov'] * fraction)
        poses.append(x.copy()); covs.append(P.copy())
    return {'t': times, 'pose': np.asarray(poses), 'P': np.asarray(covs), 'nu': np.asarray(nus),
            'nis': np.asarray(nises), 'innovation_t': np.asarray(scan_t), 'scans': scan_pose,
            'offset': tau, 'dropped': dropped}


def localization_metrics(out, truth):
    """ATE và dải χ² hai phía 95%; NIS ở đây chưa bị cắt bởi gating."""
    gt = np.array([S.interpolate_pose(truth['t'], truth['pose'], t) for t in out['t']])
    errors = out['pose'] - gt
    errors[:, 2] = wrap(errors[:, 2])
    nees = np.einsum('ni,nij,nj->n', errors, np.linalg.inv(out['P']), errors)
    nis = out['nis']
    return {'ate': float(np.sqrt(np.mean(np.sum(errors[:, :2]**2, axis=1)))),
            'nees_in_band': float(np.mean((nees >= .216) & (nees <= 9.348))),
            'nis_in_band': float(np.mean((nis >= .051) & (nis <= 7.378))) if len(nis) else 0.,
            'nis_mean': float(nis.mean()) if len(nis) else 0., 'dropped': out['dropped']}


def run_a(seeds, split='eval', settings=None, noise_seed=0):
    """Quét offset trên tuning; eval chỉ chạy cấu hình đã chốt."""
    settings = settings or [{'mode': m, 'use_gyro': g} for m in POSE_MODES for g in (False, True)]
    rows = []
    for i, seed in enumerate(seeds):
        for offset in OFFSETS:
            data, truth = dataset(int(seed), split, i, noise_seed, offset)
            estimate = None
            for setting in settings:
                if setting['mode'] == 'compensated' and estimate is None:
                    estimate = S.estimate_time_offset(data)
                out = localize(data, **setting, tau=estimate if setting['mode'] == 'compensated' else 0.)
                rows.append({'seed': int(seed), 'split': split, 'offset': offset, **setting,
                             'estimated_offset': out['offset'], **localization_metrics(out, truth)})
    return rows


def choose(rows, setting, metric, maximize=False):
    """Chọn bằng trung bình metric trên tuning, hoà thì thứ tự cấu hình ổn định."""
    if not rows or any(r.get('split') != 'tuning' for r in rows):
        raise ValueError('Chỉ được chọn trên seed tuning của mô phỏng 2D')
    groups = {}
    for row in rows:
        key = tuple(row[k] for k in setting)
        groups.setdefault(key, []).append(float(row[metric]))
    best = min(groups, key=lambda k: ((-1 if maximize else 1) * float(np.mean(groups[k])), str(k)))
    return dict(zip(setting, best))


def _ped_at(truth, t):
    """Nội suy ground truth chỉ trong lớp chấm điểm mô phỏng 2D."""
    return np.array([[np.interp(t, truth['t'], truth['pedestrians'][:, j, k])
                      for k in range(4)] for j in range(4)])


def tracking_run(data, truth, sigma_a=1.0):
    """Tracking chỉ nhận detection/pose ước lượng; truth dùng cho liên kết chấm điểm."""
    out = localize(data)
    tracker = Tracker(sigma_a=sigma_a)
    frames, observations = [], []
    for i, scan in enumerate(data['scans']):
        if i not in out['scans']:
            continue
        t, pose, pose_cov = out['scans'][i]
        raw = np.asarray(scan['detections'], float).reshape(-1, 2)
        norms = np.linalg.norm(raw, axis=1, keepdims=True)
        centered = raw + (2 * .25 / np.pi) * raw / np.maximum(norms, 1e-9)
        c, s = np.cos(pose[2]), np.sin(pose[2])
        rot = np.array([[c, -s], [s, c]])
        detections = centered @ rot.T + pose[:2]
        cov = rot @ scan['detection_cov'] @ rot.T + pose_cov[:2, :2]
        tracks = tracker.update(t, detections, cov)
        gt = _ped_at(truth, t)
        ids = [tr['id'] for tr in tracks]
        xy = np.array([tr['x'][:2] for tr in tracks]).reshape(-1, 2)
        frames.append(((np.arange(4), gt[:, :2]), (np.array(ids), xy)))
        if i % 5 != 0 or t < 1. or t > truth['t'][-1] - 3.:
            continue
        matched = {}
        costs = _dist(gt[:, :2], xy)
        if costs.size:
            rr, cc = hungarian_numpy(costs)
            matched = {int(a): tracks[int(b)] for a, b in zip(rr, cc) if costs[a, b] <= .5}
        for person in range(4):
            observations.append((float(t), person, matched.get(person), pose.copy()))
    return frames, observations


def score_predictions(observations, truth):
    """ADE/FDE/miss theo mô hình, loại và horizon; predictor không nhận truth."""
    groups = {}
    for t, person, track, pose in observations:
        if track is None:
            continue
        x = track['x']
        omega = S.estimate_turn_rate(track['history'])
        for horizon in HORIZONS:
            offsets = np.arange(.1, horizon + .01, .1)
            gt = np.array([_ped_at(truth, t + h)[person, :2] for h in offsets])
            predictions = {'cv': S.predict_cv(x, offsets), 'ctrv': S.predict_ctrv(x, offsets, omega),
                           'static': S.predict_static(x, offsets)}
            for model, pred in predictions.items():
                key = (model, truth['kinds'][person], horizon)
                groups.setdefault(key, []).append(S.prediction_metrics(pred, gt))
    return [{'model': k[0], 'kind': k[1], 'horizon': k[2], 'n': len(v),
             **{m: float(np.mean([r[m] for r in v])) for m in ('ade', 'fde', 'miss')}}
            for k, v in sorted(groups.items())]


def stop_metrics(observations, truth):
    """Nguy hiểm thật trong 2 s và độ phủ thực nghiệm 3σ với hai giá trị C."""
    counts = {(C, rule): {'missed_stops': 0, 'extra_stops': 0, 'danger': 0, 'n': 0, 'missing_track': 0}
              for C in (.1, 1.2) for rule in ('worst_case', 'predictive')}
    coverage = {'cv_right': [], 'cv_wrong': []}
    for t, person, track, robot in observations:
        future = np.arange(.1, 2.01, .1)
        ped_gt = np.array([_ped_at(truth, t + h)[person, :2] for h in future])
        robot_gt = np.array([S.interpolate_pose(truth['t'], truth['pose'], t + h)[:2] for h in future])
        danger = bool(np.min(np.linalg.norm(ped_gt - robot_gt, axis=1)) < .5)
        missing = track is None
        if not missing:
            state, P = track['x'], track['P']
            distance = np.linalg.norm(state[:2] - robot[:2])
            line = (state[:2] - robot[:2]) / max(distance, 1e-9)
            tau = .65
            A = np.array([[1, 0, tau, 0], [0, 1, 0, tau]])
            bound = 3 * np.sqrt(max(0., line @ A @ P @ A.T @ line))
            err = line @ (S.predict_cv(state, [tau])[0] - _ped_at(truth, t + tau)[person, :2])
            category = 'cv_right' if truth['kinds'][person] == 'cv' else 'cv_wrong'
            coverage[category].append(float(err <= bound))
        for (C, rule), count in counts.items():
            # Không có track thì dừng bảo thủ; vẫn tính đủ mọi người/thời điểm.
            threshold = 0. if missing else (protective_distance(C) if rule == 'worst_case' else predictive_distance(state, P, robot, C))
            stop = missing or bool(distance < threshold)
            count['n'] += 1; count['danger'] += int(danger)
            count['missing_track'] += int(missing)
            count['missed_stops'] += int(danger and not stop)
            count['extra_stops'] += int(stop and not danger)
    return ([{'C': C, 'rule': rule, **v} for (C, rule), v in counts.items()],
            {k: {'coverage': float(np.mean(v)) if v else None, 'n': len(v)} for k, v in coverage.items()})


def run_b(seeds, split='eval', settings=None, noise_seed=0):
    """Chọn sigma_a trên tuning và so ba bộ dự đoán có quy tắc cố định."""
    rows = []
    for i, seed in enumerate(seeds):
        data, truth = dataset(int(seed), split, i, noise_seed)
        for sigma in settings or SIGMAS:
            frames, observations = tracking_run(data, truth, sigma)
            prediction = score_predictions(observations, truth)
            stops, coverage = stop_metrics(observations, truth)
            if not prediction:
                raise ValueError('Không có dự đoán hợp lệ để chấm mô phỏng 2D')
            metric = evaluate(frames)
            rows.append({'seed': int(seed), 'split': split, 'sigma_a': float(sigma),
                         **metric, 'predictions': prediction, 'stops': stops, 'coverage': coverage,
                         'fde': float(np.mean([r['fde'] for r in prediction if r['model'] == 'cv']))
                         })
    return rows


def diagnostic_signals(data):
    """Residual quan sát: beacon–bánh xe, gyro–bánh xe và lệch thời gian."""
    tau = S.estimate_time_offset(data)
    odom = data['odom']; ot = np.array([o['t'] for o in odom])
    wheel_rate = np.array([o['ds'] / o['dt'] for o in odom])
    turn_rate = np.array([o['dtheta'] / o['dt'] for o in odom])
    times, poses, gaps = [], [], []
    all_stamps = np.array([scan['t'] for scan in data['scans']])
    nominal_period = float(np.median(np.diff(all_stamps)))
    for scan_index, scan in enumerate(data['scans']):
        if len(scan['beacon_ids']) < 2:
            continue
        # Hai beacon đã biết xác định phép quay giữa hai hệ toạ độ.
        beacon = data['beacons'][scan['beacon_ids']]
        local = scan['z'][:, 0, None] * np.c_[np.cos(scan['z'][:, 1]), np.sin(scan['z'][:, 1])]
        lc, bc = local - local.mean(axis=0), beacon - beacon.mean(axis=0)
        heading = np.arctan2(np.sum(lc[:, 0] * bc[:, 1] - lc[:, 1] * bc[:, 0]), np.sum(lc * bc))
        c, sn = np.cos(heading), np.sin(heading)
        rot = np.array([[c, -sn], [sn, c]])
        xy = np.mean(beacon - local @ rot.T, axis=0)
        times.append(float(scan['t']) - tau); poses.append([*xy, heading])
        gaps.append(float(all_stamps[scan_index] - all_stamps[scan_index - 1] - nominal_period) if scan_index else 0.)
    t, poses = np.asarray(times), np.asarray(poses)
    # A 1 s chord suppresses range noise; signed speed residual detects wheel slip.
    wheel, gyro, temporal = np.zeros(len(t)), np.zeros(len(t)), np.asarray(gaps)
    for i in range(10, len(t)):
        j = i - 10; dt = t[i] - t[j]
        if dt <= 0:
            continue
        mask = (ot > t[j]) & (ot <= t[i])
        if not mask.any():
            continue
        measured = np.linalg.norm(poses[i, :2] - poses[j, :2])
        increments = [o for o, keep in zip(odom, mask) if keep]
        theta = poses[j, 2]
        delta = np.zeros(2)
        for o in increments:
            delta += o['ds'] * np.array([np.cos(theta), np.sin(theta)])
            theta += o['dtheta']
        wheel[i] = (np.linalg.norm(delta) - measured) / dt
        gm = (data['gyro']['t'] > t[j]) & (data['gyro']['t'] <= t[i])
        gyro[i] = float(data['gyro']['rate'][gm].mean() - turn_rate[mask].mean()) if gm.any() else 0.

    # Preserve physical residual units for classification; NIS remains a separate test.
    out = localize(data, tau=tau)
    nis = np.array([np.mean(out['nis'][abs(out['innovation_t'] - ti) < .06])
                    if np.any(abs(out['innovation_t'] - ti) < .06) else 2. for ti in t])
    return {'t': t, 'nis': nis, 'wheel_residual': wheel, 'gyro_residual': gyro,
            'time_residual': temporal}


def run_c(seeds, split='eval', settings=None, noise_seed=0):
    """NIS cửa sổ và CUSUM: chỉ chấm độ trễ sau suy luận không dùng truth."""
    rows = []
    configs = settings or [{'method': method, 'h': h} for method in METHODS for h in (4., 5.)]
    for i, seed in enumerate(seeds):
        data, truth = dataset(int(seed), split, i, noise_seed)
        diag = diagnostic_signals(data)
        for config in configs:
            trace = S.diagnose(diag, return_trace=True, **config)
            diagnosis = {k: trace[k] for k in ('fault', 'onset')}
            fault = truth['fault']
            onset = fault.get('onset')
            events = trace['events']
            false = sum(onset is None or event['onset'] < onset for event in events)
            post = [event for event in events if onset is not None and event['onset'] >= onset
                    and event['fault'] == fault['type']]
            detected = bool(post)
            delay = post[0]['onset'] - onset if post else (float(truth['t'][-1]) - onset if onset is not None else 0.)
            correct = diagnosis['fault'] == fault['type'] and (onset is None or
                      (diagnosis['onset'] is not None and diagnosis['onset'] >= onset))
            rows.append({'seed': int(seed), 'split': split, **config, 'diagnosis': diagnosis,
                         'delay': delay, 'detected': detected, 'delay_censored': onset is not None and not detected,
                         'false_alarms_per_min': false / max(1e-9, (onset or truth['t'][-1]) / 60.),
                         'correct': bool(correct), 'loss': delay + 30 * (not correct) + 10 * false})
    return rows


def run_experiment(name, seeds, noise_seed=0):
    """Chốt cấu hình bằng tuning trước, rồi chạy duy nhất cấu hình đó trên eval."""
    fn, keys, metric = {'A': (run_a, ('mode', 'use_gyro'), 'ate'),
                        'B': (run_b, ('sigma_a',), 'fde'),
                        'C': (run_c, ('method', 'h'), 'loss')}[name]
    tuning = fn(seeds['tuning'], 'tuning', noise_seed=noise_seed)
    chosen = choose(tuning, keys, metric)
    settings = [chosen['sigma_a']] if name == 'B' else [chosen]
    ev = fn(seeds['eval'], settings=settings, noise_seed=noise_seed)
    return {'chosen': chosen, 'rows': tuning + ev}


def aggregate(sections):
    """Metric coach dùng hiệu chuẩn ngưỡng, không chọn ngưỡng theo bài học viên."""
    a = [r for r in sections['A']['rows'] if r['split'] == 'eval']
    b = [r for r in sections['B']['rows'] if r['split'] == 'eval']
    c = [r for r in sections['C']['rows'] if r['split'] == 'eval']
    result = {'ate': max(r['ate'] for r in a), 'nees_in_band': min(r['nees_in_band'] for r in a),
            'nis_in_band': min(r['nis_in_band'] for r in a), 'fde': max(r['fde'] for r in b),
            'HOTA': min(r['HOTA'] for r in b), 'IDF1': min(r['IDF1'] for r in b),
            **({'diagnosis_accuracy': float(np.mean([r['correct'] for r in c])),
                'detection_delay': max(r['delay'] for r in c),
                'false_alarms_per_min': max(r['false_alarms_per_min'] for r in c)}
               if c and all('correct' in r for r in c) else {})}
    return result
