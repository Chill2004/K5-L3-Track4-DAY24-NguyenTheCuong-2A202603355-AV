"""Thí nghiệm khoá của nhánh AV (mô phỏng 2D, FusionNight); HOTA port từ Track 4 mot_metrics."""
from __future__ import annotations

import numpy as np
from avsim.assign import hungarian_numpy as linear_sum_assignment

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



# ====================================================================== dữ liệu mô phỏng 2D
import contextlib
import math
from functools import lru_cache

import avsim.scenarios.fusion_night as _fn
from avsim.metrics import ASSOC_GATE_M, _matches, score_fusion
from avsim.runner import run_tracker
from avsim.scenarios import FusionNight

from . import scaffold as K
from . import solution as S

HOTA_THR_M = 2.0  # nuScenes dùng ngưỡng tâm 2 m cho xe
LAGS = (0.0, 0.05, 0.10, 0.15, 0.25, 0.40)
A_SETTINGS = [{'time_source': 'stamp', 'lag': lag} for lag in LAGS] + [{'time_source': 'arrival', 'lag': 0.15}]
MODELS = ('cv', 'ctrv', 'multi')
P_STARS = (0.05, 0.1, 0.2, 0.3, 0.5)
C_SETTINGS = [{'refine_tau': False}, {'refine_tau': True}]
# Lỗi của 4 seed tuning TN C (biết trước, onset 10 s); seed eval để kịch bản tự bốc lỗi ẩn.
TUNE_FAULTS = ({'sensor': 'radar', 'type': 'bias'}, {'sensor': 'camera', 'type': 'latency'},
               {'sensor': 'lidar', 'type': 'dropout'}, {'sensor': 'camera', 'type': 'bias'})
TUNE_ONSET = 10.0
LANE_HALF_M = 1.85  # nửa bề rộng làn: tâm xe qua vạch làn ego là thời điểm cắt làn
WARN_HORIZON_S = 3.0
TTC_WARN_S = 3.0
WARN_WINDOW = (3.5, 0.0)  # cảnh báo đúng nếu sớm tối đa 3,5 s và không muộn hơn lúc tâm xe qua vạch làn
MISS_COST = 4.0
PRED_EVERY = 10  # bước 20 Hz giữa hai lần phát dự đoán (0,5 s)


@contextlib.contextmanager
def _noise(noise_seed):
    """Đổi riêng luồng nhiễu đo (kịch bản, lỗi và quỹ đạo giữ nguyên) để hiệu chuẩn ngưỡng."""
    if not noise_seed:
        yield
        return
    original = _fn.make_rng

    def patched(seed, *names):
        return original(seed, *names, noise_seed) if names and names[0] == 'meas' else original(seed, *names)

    _fn.make_rng = patched
    try:
        yield
    finally:
        _fn.make_rng = original


@lru_cache(maxsize=48)
def dataset(seed, split='eval', index=0, noise_seed=0, faulty=True):
    """``(meas, truth, road)`` của một seed. Tuning sạch (TN A/B) dùng ``faulty=False``; tuning TN C gắn lỗi
    biết trước theo ``index``; eval luôn có lỗi ẩn do kịch bản bốc."""
    if split == 'eval':
        fault = None
    elif not faulty:
        fault = False
    else:
        fault = {**TUNE_FAULTS[index % len(TUNE_FAULTS)], 'onset': TUNE_ONSET}
    with _noise(noise_seed):
        scenario = FusionNight(int(seed), fault=fault)
        meas = scenario.measurements()
        truth = scenario.ground_truth()
    return meas, truth, scenario.road


def frames_from(est, truth):
    """Khung cho HOTA/IDF1: GT là actor trong vùng chấm; giả thuyết là track trong cùng vùng quanh ego."""
    ego = truth['ego']
    ids = np.asarray(truth['ids'])
    frames = []
    for k in range(est['x'].shape[0]):
        sc = np.nonzero(truth['scorable'][k])[0]
        g = (ids[sc].tolist(), truth['pos'][k, sc])
        c, s = math.cos(ego[k, 3]), math.sin(ego[k, 3])
        hid, hxy = [], []
        for q in range(est['x'].shape[1]):
            x = est['x'][k, q]
            if est['ids'][k, q] < 0 or not np.all(np.isfinite(x[:2])):
                continue
            dx, dy = x[0] - ego[k, 1], x[1] - ego[k, 2]
            lx, ly = c * dx + s * dy, -s * dx + c * dy
            if 5 < lx < 70 and abs(ly) < 20:
                hid.append(int(est['ids'][k, q])); hxy.append(x[:2])
        frames.append((g, (hid, np.asarray(hxy).reshape(-1, 2))))
    return frames


def tracking_metrics(est, truth, n_late=None):
    f = score_fusion(truth, est)
    m = evaluate(frames_from(est, truth), HOTA_THR_M)
    out = {'rmse_pos': f['rmse_pos'], 'rmse_vel': f['rmse_vel'], 'mota': f['mota'],
           'id_switches': int(f['id_switches']), 'nis_mean': f['nis_mean'],
           'nis_in_band': f['nis_frac_inside'], 'nees_in_band': f['nees_frac_inside'],
           'HOTA': m['HOTA'], 'DetA': m['DetA'], 'AssA': m['AssA'], 'IDF1': m['IDF1']}
    if n_late is not None:
        out['n_late'] = int(n_late)
    return {k: (float(v) if isinstance(v, (float, np.floating)) else v) for k, v in out.items()}


# ====================================================================== TN A · thời gian
def run_a(seeds, split='eval', settings=None, noise_seed=0):
    """Quét bộ đệm sắp xếp lại (lag) và cách lấy thời gian; eval chỉ chạy cấu hình đã chốt."""
    rows = []
    for i, seed in enumerate(seeds):
        meas, truth, _ = dataset(int(seed), split, i, noise_seed, split == 'eval')
        for setting in settings or A_SETTINGS:
            trk = K.Tracker()
            est, _ = run_tracker(trk, meas, lag=setting['lag'], time_source=setting['time_source'])
            rows.append({'seed': int(seed), 'split': split, **setting, **tracking_metrics(est, truth, trk.n_late)})
    return rows


# ====================================================================== TN B · dự đoán và phanh
def _ego_lane(road, ego_row):
    s, d, _ = road.project(ego_row[1], ego_row[2])
    return float(s), float(road.lane_d(int(road.lane_index(float(d)))))


def intrusion_time(truth, road, actor_id=2):
    """Lúc tâm actor ``actor_id`` (xe cắt làn) qua vạch làn ego lần đầu (ground truth)."""
    a = list(np.asarray(truth['ids'])).index(actor_id)
    for k in range(len(truth['t'])):
        _, dc = _ego_lane(road, truth['ego'][k])
        _, d, _ = road.project(*truth['pos'][k, a])
        if abs(float(d) - dc) <= LANE_HALF_M:
            return float(truth['t'][k])
    return None


def _enters_corridor(xy_mode, road, dc, s_e, v, hmask):
    """Mode có đưa tâm vật qua vạch làn ego trong ``WARN_HORIZON_S`` với TTC tới điểm xâm nhập < 3 s không."""
    for h in np.nonzero(hmask)[0]:
        s_o, d_o, _ = road.project(*xy_mode[h])
        if abs(float(d_o) - dc) <= LANE_HALF_M:
            gap = float(s_o) - (s_e + v * S.HORIZONS[h])
            return gap > 0 and gap / v < TTC_WARN_S
    return False


def warnings(meas, pred, road, p_star):
    """Luật phanh khoá: một mode có xác suất ≥ ``p_star`` đưa tâm track qua vạch làn ego trong 3 s tới, và
    khoảng cách dọc tới điểm xâm nhập chia tốc độ ego < 3 s (TTC). Track đang ở trong làn ego bị loại ở
    ``brake_metrics`` (đó là xe phía trước, không phải cắt làn).

    Returns:
        list ``(issue_index, slot)``.
    """
    out = []
    hmask = S.HORIZONS <= WARN_HORIZON_S + 1e-9
    for p, t0 in enumerate(pred['t_issue']):
        k = int(round(t0 / meas['dt']))
        e = meas['ego'][k]
        s_e, dc = _ego_lane(road, e)
        v = max(float(e[4]), 1.0)
        for q in np.nonzero(pred['ids'][p] >= 0)[0]:
            xy = pred['xy'][p, q]
            if any(pred['prob'][p, q, m] >= p_star and np.all(np.isfinite(xy[m, hmask]))
                   and _enters_corridor(xy[m], road, dc, s_e, v, hmask) for m in range(xy.shape[0])):
                out.append((p, int(q)))
    return out


def _inside_now(est, k, q, road, dc):
    _, d, _ = road.project(*est['x'][k, q, :2])
    return abs(float(d) - dc) <= LANE_HALF_M


def brake_metrics(meas, truth, est, pred, road, p_star, matches=None):
    """Chấm luật phanh: cảnh báo đúng là trên track ghép với xe cắt làn, trong cửa sổ quanh lúc xâm nhập."""
    matches = matches if matches is not None else _matches(est, truth, ASSOC_GATE_M)
    t_int = intrusion_time(truth, road)
    a_cut = list(np.asarray(truth['ids'])).index(2)
    first_true, false_times = None, set()
    for p, q in warnings(meas, pred, road, p_star):
        k = int(round(pred['t_issue'][p] / meas['dt']))
        _, dc = _ego_lane(road, meas['ego'][k])
        if _inside_now(est, k, q, road, dc):
            continue  # đã ở trong làn ego: đó là bám xe trước, không phải cảnh báo cắt làn
        t0 = float(pred['t_issue'][p])
        on_cut = t_int is not None and matches[k].get(q) == a_cut
        if on_cut and t0 > t_int + WARN_WINDOW[1]:
            continue  # cảnh báo muộn trên đúng xe cắt làn: không được điểm, cũng không tính là báo nhầm
        true = on_cut and t0 >= t_int - WARN_WINDOW[0]
        if true:
            first_true = t0 if first_true is None else min(first_true, t0)
        else:
            false_times.add(t0)
    warned = first_true is not None
    fa = len(false_times)
    minutes = len(pred['t_issue']) * PRED_EVERY * meas['dt'] / 60.0
    return {'p_star': float(p_star), 'warned': warned, 'lead': (t_int - first_true) if warned else None,
            'false_alarms': fa, 'fa_per_min': fa / max(minutes, 1e-9),
            'cost': MISS_COST * (not warned) + fa}


def prediction_metrics(meas, truth, est, pred, matches):
    """ADE/FDE của mode xác suất cao nhất, miss (FDE@6 s > 2 m), minFDE và brier-minFDE (tính lại ở đây)."""
    N = est['x'].shape[0]
    H = len(S.HORIZONS)
    ade, f1, f3, f6, mn, br = [], [], [], [], [], []
    for p, t0 in enumerate(pred['t_issue']):
        k = int(round(t0 / meas['dt']))
        if k + PRED_EVERY * H >= N:
            continue
        for q, a in matches[k].items():
            if pred['ids'][p, q] < 0:
                continue
            gt = truth['pos'][k + PRED_EVERY * np.arange(1, H + 1), a]
            xy, pr = pred['xy'][p, q], pred['prob'][p, q]
            if not np.all(np.isfinite(xy[0])):
                continue
            err = np.linalg.norm(xy - gt[None], axis=2)  # (M, H)
            top = int(np.argmax(pr))
            ade.append(err[top].mean()); f1.append(err[top, 1]); f3.append(err[top, 5]); f6.append(err[top, -1])
            b = int(np.argmin(err[:, -1]))
            mn.append(err[b, -1]); br.append(err[b, -1] + (1.0 - pr[b]) ** 2)
    mean = (lambda v: float(np.mean(v)) if v else 0.0)
    return {'ade': mean(ade), 'fde1': mean(f1), 'fde3': mean(f3), 'fde6': mean(f6),
            'miss_rate': mean([x > 2.0 for x in f6]), 'min_fde6': mean(mn), 'brier_min_fde6': mean(br),
            'n_pred': len(f6)}


def run_b(seeds, split='eval', settings=None, noise_seed=0, lag=0.15):
    """Mỗi seed một dòng: so sánh CV/CTRV/đa mode và quét ngưỡng xác suất của luật phanh."""
    rows = []
    for i, seed in enumerate(seeds):
        meas, truth, road = dataset(int(seed), split, i, noise_seed, split == 'eval')
        est, _ = run_tracker(K.Tracker(), meas, lag=lag)
        matches = _matches(est, truth, ASSOC_GATE_M)
        preds = {m: K.predict_tracks(meas, est, road, mode=m) for m in MODELS}
        chosen = settings[0] if settings else None
        p_list = [chosen['p_star']] if chosen else P_STARS
        row = {'seed': int(seed), 'split': split, 'lag': float(lag),
               'predictions': [{'model': m, **prediction_metrics(meas, truth, est, preds[m], matches)} for m in MODELS],
               'brake': [brake_metrics(meas, truth, est, preds['multi'], road, p, matches) for p in p_list],
               't_intrusion': intrusion_time(truth, road)}
        if chosen:
            row.update(chosen)
            sel = next(x for x in row['predictions'] if x['model'] == chosen['model'])
            row.update({k: sel[k] for k in ('ade', 'fde1', 'fde3', 'fde6', 'miss_rate', 'min_fde6', 'brier_min_fde6')})
            row.update({k: v for k, v in row['brake'][0].items() if k != 'p_star'})
        rows.append(row)
    return rows


def choose_b(rows):
    """Mô hình: FDE@6 s trung bình nhỏ nhất; ngưỡng phanh: chi phí 4·bỏ sót + báo động giả nhỏ nhất (tuning)."""
    if not rows or any(r.get('split') != 'tuning' for r in rows):
        raise ValueError('Chỉ được chọn trên seed tuning của mô phỏng 2D')
    fde = {m: np.mean([next(x['fde6'] for x in r['predictions'] if x['model'] == m) for r in rows]) for m in MODELS}
    cost = {p: np.mean([next(x['cost'] for x in r['brake'] if x['p_star'] == p) for r in rows]) for p in P_STARS}
    return {'model': min(MODELS, key=lambda m: (fde[m], MODELS.index(m))),
            'p_star': min(P_STARS, key=lambda p: (cost[p], p))}


# ====================================================================== TN C · chẩn đoán và sửa
@lru_cache(maxsize=48)
def _loo(seed, split, index, noise_seed, lag):
    meas, _, _ = dataset(seed, split, index, noise_seed)
    return K.loo_innovations(meas, lag=lag)


def diagnose_seed(seed, split='eval', index=0, noise_seed=0, lag=0.15):
    meas, _, _ = dataset(int(seed), split, index, noise_seed)
    return S.diagnose(meas, _loo(int(seed), split, index, noise_seed, float(lag)))


def public_diagnosis(dg):
    keep = ('sensor', 'type', 'onset', 'score', 'code', 'estimate')
    return {k: dg.get(k) for k in keep}


def run_c(seeds, split='eval', settings=None, noise_seed=0, lag=0.15):
    """Chẩn đoán từ innovation bỏ-một-cảm-biến (không dùng truth), sửa, rồi chấm tracking trước/sau sửa."""
    rows = []
    for i, seed in enumerate(seeds):
        meas, truth, _ = dataset(int(seed), split, i, noise_seed)
        dg = diagnose_seed(seed, split, i, noise_seed, lag)
        trk = K.Tracker()
        est0, _ = run_tracker(trk, meas, lag=lag)
        before = tracking_metrics(est0, truth)
        fault = truth['fault'] or {}
        for setting in settings or C_SETTINGS:
            est, chosen, info = K.run_fixed(meas, dg, lag=lag, refine_tau=setting['refine_tau'])
            after = tracking_metrics(est, truth)
            correct = dg.get('sensor') == fault.get('sensor') and dg.get('type') == fault.get('type')
            onset_err = (abs(dg['onset'] - fault['onset']) if correct and dg.get('onset') is not None
                         and fault.get('onset') is not None else None)
            rows.append({'seed': int(seed), 'split': split, 'lag': float(lag), **setting,
                         'diagnosis': public_diagnosis(dg),
                         'applied': {'sensor': (chosen or {}).get('sensor'), 'type': (chosen or {}).get('type')},
                         'tau_hat': info.get('tau_hat'),
                         **{f'pre_{k}': v for k, v in before.items()}, **after,
                         'correct': bool(correct), 'onset_error': onset_err})
    return rows


# ====================================================================== điều phối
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


A_KEYS, C_KEYS = ('time_source', 'lag'), ('refine_tau',)


def lag_from(a_chosen):
    """Lag đã chốt ở TN A dùng cho B và C (chọn 'arrival' thì quay về lag mặc định 0,15 s)."""
    return float(a_chosen['lag']) if a_chosen.get('time_source') == 'stamp' else 0.15


def run_experiment(name, seeds, noise_seed=0, lag=0.15):
    """Chốt cấu hình bằng tuning trước, rồi chạy duy nhất cấu hình đó trên eval."""
    if name == 'A':
        tuning = run_a(seeds['tuning'], 'tuning', noise_seed=noise_seed)
        chosen = choose(tuning, A_KEYS, 'rmse_pos')
        ev = run_a(seeds['eval'], settings=[chosen], noise_seed=noise_seed)
    elif name == 'B':
        tuning = run_b(seeds['tuning'], 'tuning', noise_seed=noise_seed, lag=lag)
        chosen = choose_b(tuning)
        ev = run_b(seeds['eval'], settings=[chosen], noise_seed=noise_seed, lag=lag)
    else:
        tuning = run_c(seeds['tuning'], 'tuning', noise_seed=noise_seed, lag=lag)
        chosen = choose(tuning, C_KEYS, 'rmse_pos')
        ev = run_c(seeds['eval'], settings=[chosen], noise_seed=noise_seed, lag=lag)
    return {'chosen': chosen, 'rows': tuning + ev}


def aggregate(sections):
    """Trung vị qua 4 seed eval: tracking chấm SAU khi sửa (TN C), FDE@6 s của mô hình đã chốt (TN B)."""
    b = [r for r in sections['B']['rows'] if r['split'] == 'eval']
    c = [r for r in sections['C']['rows'] if r['split'] == 'eval']
    med = (lambda key, rows: float(np.median([r[key] for r in rows])))
    # Trước reveal, metric sau sửa của eval TN C bị ẩn: chỉ chấm những gì đã có.
    out = {k: med(k, c) for k in ('rmse_pos', 'mota', 'HOTA', 'IDF1', 'nis_mean', 'nis_in_band', 'nees_in_band')
           if c and all(k in r for r in c)}
    if b:
        out['fde6'] = med('fde6', b)
    if c and all('correct' in r for r in c):
        out['diagnosis_accuracy'] = float(np.mean([r['correct'] for r in c]))
    return out
