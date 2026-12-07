"""Kiểm tra TODO, bonus và quy trình của nhánh AV (mô phỏng 2D FusionNight).

Mỗi test_todoN gọi trực tiếp lời giải: starter phải FAIL cho TODO chưa làm.
Chạy riêng một nhóm: python -m pytest -q tests -k todo4.
"""
import csv
import datetime as dt
import importlib.util
import json
import math
import os
from pathlib import Path

import numpy as np
import pytest

from av_lab import experiments as ex
from av_lab import scaffold as K
from av_lab import solution as sol
from avsim.road import Road
from avsim.seeds import student_seed

MSSV = "2024001"


def bonus(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except NotImplementedError:
        pytest.skip("bonus chưa làm")


def assert_covariance(P, strict=False):
    assert np.isfinite(P).all()
    np.testing.assert_allclose(P, P.T, atol=1e-11)
    assert np.linalg.eigvalsh(P).min() > (0 if strict else -1e-12)


def tune_seed(i):
    return student_seed(24, f"{MSSV}-T{i}", "CS09")


# ---------------------------------------------------------------- TODO 1 · mô hình CV
def test_todo1_cv_transition_and_process_noise_match_white_acceleration_model():
    dt_, q = 0.1, 2.0
    F = sol.cv_transition(dt_)
    np.testing.assert_allclose(F, [[1, 0, dt_, 0], [0, 1, 0, dt_], [0, 0, 1, 0], [0, 0, 0, 1]])
    Q = sol.process_noise(dt_, math.sqrt(q))
    block = q * np.array([[dt_**4 / 4, dt_**3 / 2], [dt_**3 / 2, dt_**2]])
    for axis in (0, 1):
        idx = np.ix_([axis, axis + 2], [axis, axis + 2])
        np.testing.assert_allclose(Q[idx], block, rtol=1e-12, atol=1e-15)
    assert Q[0, 1] == Q[0, 3] == Q[1, 2] == 0
    assert_covariance(Q)
    x = np.array([1.0, 2.0, 3.0, -1.0])
    np.testing.assert_allclose(sol.cv_transition(.5) @ x, [2.5, 1.5, 3.0, -1.0])


# ---------------------------------------------------------------- TODO 2 · đo cực + Joseph
def numeric_jacobian(x4, ego, m, eps=1e-5):
    J = np.zeros((m, 4))
    for k in range(4):
        d = np.zeros(4); d[k] = eps
        diff = sol.h_polar(x4 + d, ego, m) - sol.h_polar(x4 - d, ego, m)
        diff[1] = sol.wrap_angle(diff[1])
        J[:, k] = diff / (2 * eps)
    return J


def test_todo2_polar_measurement_and_analytic_jacobian():
    x4 = np.array([30.0, 8.0, 12.0, 1.5])
    ego = (2.0, -1.0, 0.3, 15.0, 2.0)
    r, b, rr = sol.h_polar(x4, ego)
    dx, dy = 28.0, 9.0
    assert r == pytest.approx(math.hypot(dx, dy))
    assert b == pytest.approx(sol.wrap_angle(math.atan2(dy, dx) - 0.3))
    assert rr == pytest.approx(((12.0 - 15.0) * dx + (1.5 - 2.0) * dy) / math.hypot(dx, dy))
    assert sol.h_polar(x4, ego, 2).shape == (2,)
    for m in (2, 3):
        np.testing.assert_allclose(sol.H_polar(x4, ego, m), numeric_jacobian(x4, ego, m), atol=1e-6)


def test_todo2_bearing_wraps_across_pi():
    ego = (0.0, 0.0, 0.0, 0.0, 0.0)
    above = sol.h_polar(np.array([-20.0, 0.01, 0, 0]), ego, 2)[1]
    below = sol.h_polar(np.array([-20.0, -0.01, 0, 0]), ego, 2)[1]
    assert -math.pi <= above < math.pi and -math.pi <= below < math.pi
    assert abs(sol.wrap_angle(above - below)) < 1e-3
    assert sol.wrap_angle(math.pi) == pytest.approx(-math.pi)


def test_todo2_joseph_update_matches_kalman_formula_and_wraps_bearing():
    x = np.array([30.0, 8.0, 12.0, 1.5])
    P = np.diag([4.0, 3.0, 2.0, 1.0]) + 0.2
    ego = (2.0, -1.0, 0.3, 15.0, 2.0)
    R = np.diag([0.25, 0.01**2, 0.04])
    H = sol.H_polar(x, ego)
    z_hat = sol.h_polar(x, ego)
    z = z_hat + np.array([0.4, 0.002, -0.1])
    x0, P0 = x.copy(), P.copy()
    xn, Pn, nu, S = sol.joseph_update(x, P, z, z_hat, H, R)
    np.testing.assert_array_equal(x, x0); np.testing.assert_array_equal(P, P0)
    S_ref = H @ P @ H.T + R
    Kg = P @ H.T @ np.linalg.inv(S_ref)
    np.testing.assert_allclose(S, S_ref, rtol=1e-10)
    np.testing.assert_allclose(xn, x + Kg @ (z - z_hat), rtol=1e-10)
    np.testing.assert_allclose(Pn, (np.eye(4) - Kg @ H) @ P, atol=1e-9)
    assert_covariance(Pn, strict=True)
    # Bearing hai phía ±π: innovation phải là góc nhỏ, không phải ≈ 2π.
    z_wrap, zh_wrap = np.array([20.0, -math.pi + 0.01]), np.array([20.0, math.pi - 0.01])
    _, _, nu_w, _ = sol.joseph_update(x, P, z_wrap, zh_wrap, H[:2], R[:2, :2])
    assert nu_w[1] == pytest.approx(0.02, abs=1e-12)


# ---------------------------------------------------------------- TODO 3 · NIS và độ trắng
def test_todo3_nis_statistic_and_chi2_band():
    S = np.array([[2.0, 0.3], [0.3, 1.0]])
    nu = np.array([0.5, -1.0])
    assert sol.nis_statistic(nu, S) == pytest.approx(float(nu @ np.linalg.inv(S) @ nu))
    rng = np.random.default_rng(1)
    out = sol.nis_consistency(np.r_[rng.chisquare(2, 4000), np.nan], 2)
    assert out["lo"] == pytest.approx(0.0506, abs=1e-3) and out["hi"] == pytest.approx(7.378, abs=1e-3)
    assert out["n"] == 4000
    assert out["mean_per_dof"] == pytest.approx(1.0, abs=0.06)
    assert out["frac_inside"] == pytest.approx(0.95, abs=0.015)
    inflated = sol.nis_consistency(4 * rng.chisquare(2, 4000), 2)
    assert inflated["mean_per_dof"] > 3 and inflated["frac_inside"] < 0.8


def test_todo3_whiteness_accepts_white_noise_and_rejects_ar1():
    rng = np.random.default_rng(2)
    white = sol.innovation_whiteness(rng.normal(size=1000))
    assert white["white"] and white["rho"].shape == (20,)
    assert white["bound"] == pytest.approx(1.96 / math.sqrt(1000))
    e = rng.normal(size=1000)
    ar = np.zeros_like(e)
    for k in range(1, len(e)):
        ar[k] = 0.8 * ar[k - 1] + e[k]
    colored = sol.innovation_whiteness(ar)
    assert not colored["white"] and colored["rho"][0] == pytest.approx(0.8, abs=0.06)


# ---------------------------------------------------------------- TODO 4 · gating + Hungarian
def test_todo4_gate_and_associate_is_optimal_and_rejects_out_of_gate():
    cost = np.array([[1.0, 2.0, 50.0], [1.5, 8.0, np.inf]])
    pairs, ut, um = sol.gate_and_associate(cost, 9.21)
    assert sorted(pairs) == [(0, 1), (1, 0)] and ut == [] and um == [2]
    pairs, ut, um = sol.gate_and_associate(np.array([[20.0, 30.0], [np.inf, 12.0]]), 9.21)
    assert pairs == [] and ut == [0, 1] and um == [0, 1]
    # Một cặp ngoài gate không được kéo cặp còn lại sang lời giải kém hơn.
    pairs, ut, um = sol.gate_and_associate(np.array([[1.0, 5.0], [100.0, 2.0], [3.0, np.inf]]), 9.21)
    assert sorted(pairs) == [(0, 0), (1, 1)] and ut == [2] and um == []


def test_todo4_empty_and_rectangular_inputs():
    assert sol.gate_and_associate(np.zeros((0, 3)), 9.21) == ([], [], [0, 1, 2])
    assert sol.gate_and_associate(np.zeros((2, 0)), 9.21) == ([], [0, 1], [])
    pairs, ut, um = sol.gate_and_associate(np.array([[4.0], [1.0], [3.0]]), 11.34)
    assert pairs == [(1, 0)] and ut == [0, 2] and um == []


# ---------------------------------------------------------------- TODO 5 · offset thời gian
def test_todo5_time_offset_recovers_synthetic_minimum():
    out = sol.estimate_time_offset(lambda tau: np.full(30, 1.0 + 25 * (tau - 0.23) ** 2))
    assert out["tau"] == pytest.approx(0.23, abs=0.005)
    assert len(out["taus"]) == len(out["score"]) == 13
    edge = sol.estimate_time_offset(lambda tau: np.full(5, 1.0 + tau))
    assert edge["tau"] == 0.0


def test_todo5_time_offset_on_camera_latency_tuning_seed():
    meas, truth, _ = ex.dataset(tune_seed(1), "tuning", 1)
    fault = truth["fault"]
    assert (fault["sensor"], fault["type"]) == ("camera", "latency")
    out = sol.estimate_time_offset(K.nis_scan_runner(meas, 2, ex.TUNE_ONSET))
    # Một bước lưới (0,05 s) cộng 0,01 s: tinh chỉnh parabol nên đưa sai số xuống dưới bước lưới.
    assert out["tau"] == pytest.approx(fault["params"]["extra_latency_s"], abs=0.06)


# ---------------------------------------------------------------- TODO 6 · CV/CTRV
def test_todo6_cv_and_ctrv_predictions():
    x4 = np.array([5.0, -2.0, 10.0, 1.0])
    cv = sol.predict_cv(x4)
    assert cv.shape == (12, 2)
    np.testing.assert_allclose(cv[-1], [65.0, 4.0])
    np.testing.assert_allclose(sol.predict_ctrv(x4, 0.0), cv, atol=1e-9)
    v, R = 10.0, 100.0
    arc = sol.predict_ctrv(np.array([0.0, 0.0, v, 0.0]), v / R, tau=math.inf, times=[3.0])[0]
    s = v * 3.0
    exact = [R * math.sin(s / R), R * (1 - math.cos(s / R))]
    np.testing.assert_allclose(arc, exact, atol=2e-3)
    assert arc[1] == pytest.approx(s * s / (2 * R), rel=0.03)
    decayed = sol.predict_ctrv(np.array([0.0, 0.0, v, 0.0]), v / R, tau=3.0, times=[3.0])[0]
    assert 0 < decayed[1] < arc[1]


def test_todo6_turn_rate_wraps_and_guards_slow_tracks():
    dt_, w = 0.05, 0.4
    ang = math.pi - 0.2 + w * dt_ * np.arange(41)  # đi qua ±π
    vel = 8.0 * np.stack([np.cos(ang), np.sin(ang)], axis=1)
    assert sol.estimate_turn_rate(vel, dt_) == pytest.approx(w, abs=1e-9)
    assert sol.estimate_turn_rate(vel[:10], dt_) == 0.0
    assert sol.estimate_turn_rate(0.1 * vel, dt_) == 0.0


# ---------------------------------------------------------------- TODO 7 · đa mode
def test_todo7_multimodal_probabilities_and_absent_lanes():
    road = Road([0.0, 400.0], [0.0, 0.0], lanes=3)
    middle = np.array([50.0, float(road.lane_d(1)), 20.0, 0.0])
    modes, prob = sol.predict_multimodal(middle, road)
    assert modes.shape == (3, 12, 2) and prob.sum() == pytest.approx(1.0)
    assert prob[0] > prob[1] > 0 and prob[1] == pytest.approx(prob[2])
    assert modes[1, -1, 1] == pytest.approx(float(road.lane_d(2)), abs=1e-6)
    assert modes[2, -1, 1] == pytest.approx(float(road.lane_d(0)), abs=1e-6)
    drifting = sol.predict_multimodal(middle + [0, 0, 0, 0.6], road)[1]
    assert drifting[1] > prob[1] and drifting[2] < prob[2]
    left = np.array([50.0, float(road.lane_d(2)), 20.0, 0.0])
    m_left, p_left = sol.predict_multimodal(left, road)
    assert p_left[1] == 0.0 and p_left.sum() == pytest.approx(1.0)
    np.testing.assert_allclose(m_left[1], m_left[0])


def test_todo7_brier_changes_with_probability_but_min_fde_does_not():
    gt = np.stack([np.linspace(1, 12, 12), np.zeros(12)], axis=1)
    modes = np.stack([gt + [0, 3.0], gt + [0, 0.5], gt + [0, -4.0]])
    a = sol.brier_min_fde(modes, [0.2, 0.7, 0.1], gt)
    b = sol.brier_min_fde(modes, [0.7, 0.2, 0.1], gt)
    assert a["best"] == b["best"] == 1
    assert a["min_fde"] == b["min_fde"] == pytest.approx(0.5)
    assert a["brier_min_fde"] == pytest.approx(0.5 + 0.3**2)
    assert b["brier_min_fde"] == pytest.approx(0.5 + 0.8**2)


# ---------------------------------------------------------------- TODO 8 · chẩn đoán
@pytest.mark.parametrize("index", range(len(ex.TUNE_FAULTS)))
def test_todo8_diagnose_finds_sensor_type_and_onset_on_tuning_faults(index):
    want = ex.TUNE_FAULTS[index]
    dg = ex.diagnose_seed(tune_seed(index), "tuning", index)
    assert (dg["sensor"], dg["type"]) == (want["sensor"], want["type"])
    assert dg["score"] > 1 and dg["code"] == ("lidar", "radar", "camera").index(want["sensor"])
    # Bias camera tỉ lệ theo tầm xa nên onset có thể ra muộn; chỉ cấm báo lỗi trước khi lỗi xảy ra.
    assert dg["onset"] >= ex.TUNE_ONSET - 1.0


def test_todo8_no_candidate_returns_empty_diagnosis():
    meas = {"t": np.arange(100) * 0.1, "sensor": np.arange(100) % 3}
    dg = sol.diagnose(meas, {})
    assert dg["sensor"] is None and dg["type"] is None and dg["score"] == 0 and dg["candidates"] == []


# ---------------------------------------------------------------- BONUS
def test_bonus_covariance_intersection_is_consistent():
    xa, Pa = np.array([0.0, 0.0]), np.diag([1.0, 4.0])
    xb, Pb = np.array([1.0, 1.0]), np.diag([4.0, 1.0])
    x, P, w = bonus(sol.ci_fuse, xa, Pa, xb, Pb)
    assert w == pytest.approx(0.5, abs=0.011)
    assert_covariance(P, strict=True)
    assert np.trace(P) <= min(np.trace(Pa), np.trace(Pb))
    # CI không bao giờ tự tin hơn KF giả định độc lập.
    P_kf = np.linalg.inv(np.linalg.inv(Pa) + np.linalg.inv(Pb))
    assert np.linalg.eigvalsh(P - P_kf).min() >= -1e-12


def test_bonus_oosm_reprocess_inserts_late_scan_in_order():
    class Recorder:
        def __init__(self):
            self.log = []

        def predict(self, t):
            self.log.append(("p", t))

        def update(self, sensor, t, z, ego):
            self.log.append(("u", t, sensor))

    import copy
    trk, history = Recorder(), []
    for t in (0.1, 0.2, 0.3):
        history.append((t, 0, None, None, copy.deepcopy(trk)))
        trk.predict(t); trk.update(0, t, None, None)
    new, hist = bonus(sol.oosm_reprocess, history, (0.15, 1, None, None))
    assert [e[1] for e in new.log if e[0] == "u"] == [0.1, 0.15, 0.2, 0.3]
    assert [h[0] for h in hist] == [0.1, 0.15, 0.2, 0.3]
    with pytest.raises(ValueError):
        sol.oosm_reprocess(history, (0.5, 1, None, None))


def test_bonus_cusum_alarms_after_shift():
    s = np.r_[np.ones(50), 3.0 * np.ones(20)]
    g, alarm = bonus(sol.cusum, s)
    assert g[:50].max() == 0 and alarm == 53
    assert bonus(sol.cusum, np.ones(100))[1] is None


# ---------------------------------------------------------------- metric (port Track 4)
def metric_frames():
    empty = ([], np.empty((0, 2)))
    return [(([1, 2], np.array([[0., 0.], [2., 0.]])),
             ([10, 20], np.array([[.05, 0.], [2., .1]]))),
            (([1, 2], np.array([[.2, 0.], [2.2, 0.]])),
             ([30, 20], np.array([[.4, 0.], [2.2, .3]]))),
            (([1], np.array([[.4, 0.]])), empty),
            (empty, ([40], np.array([[9., 9.]]))),
            (([1], np.array([[.6, 0.]])), ([10], np.array([[.6, 0.]])))]


def test_tracking_metrics_penalize_switches_misses_and_false_positives():
    frames = metric_frames()
    clear = ex.clear_mot(frames)
    assert clear["FN"] == 1 and clear["FP"] == 1 and clear["IDSW"] == 2
    assert clear["MOTA"] == pytest.approx(1. - 4. / 6.)
    assert 0 < ex.idf1(frames)["IDF1"] < 1
    exact = [((ids, xy), (ids, xy.copy())) for (ids, xy), _ in frames if len(ids)]
    assert ex.hota(exact)["HOTA"] == pytest.approx(1.)
    assert ex.idf1(exact)["IDF1"] == pytest.approx(1.)


def test_hota_matches_track4_original_at_every_alpha(monkeypatch):
    root = os.environ.get("TRACK4_SIM")
    if not root:
        pytest.skip("đặt TRACK4_SIM để đối chiếu nguồn metric Track 4")
    source = Path(root) / "labs/amr_irsim/mot_metrics.py"
    assert source.is_file(), f"không thấy nguồn metric: {source}"
    spec = importlib.util.spec_from_file_location("track4_original_mot_metrics", source)
    original = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(original)
    frames = metric_frames()
    for fn in ("clear_mot", "idf1"):
        assert getattr(ex, fn)(frames) == pytest.approx(getattr(original, fn)(frames), abs=1e-12)
    assert {k: ex.hota(frames)[k] for k in ("HOTA", "DetA", "AssA", "LocA")} == pytest.approx(
        original.hota(frames), abs=1e-12)

    class NumpyOneAlpha:
        def __init__(self, alpha):
            self.alpha = alpha

        def __getattr__(self, name):
            return getattr(np, name)

        def arange(self, *args, **kwargs):
            return np.array([self.alpha])

    for alpha in np.arange(.05, .99, .05):
        monkeypatch.setattr(original, "np", NumpyOneAlpha(alpha))
        expected = original.hota(frames)
        actual = ex.hota(frames, alphas=[alpha])
        for name in ("HOTA", "DetA", "AssA", "LocA"):
            assert actual[name] == pytest.approx(expected[name], abs=1e-12)


# ---------------------------------------------------------------- quy trình run_lab.py
@pytest.fixture
def runner(tmp_path, monkeypatch):
    import run_lab
    monkeypatch.setattr(run_lab, "RESULTS", tmp_path / "results.json")
    monkeypatch.setattr(run_lab, "RES_DIR", tmp_path / "results")
    return run_lab


def test_prediction_integrity_requires_prior_text_hash_and_locks_after_result(runner):
    res = runner.load(MSSV)
    with pytest.raises(ValueError):
        runner.need_prediction(res, "A")
    assert runner.main(["predict", "A", "quá ngắn", "--mssv", MSSV]) == 1
    text = "Trong mô phỏng 2D, dùng time stamp thay vì thời điểm đến sẽ giảm RMSE vị trí."
    assert runner.main(["predict", "A", text, "--mssv", MSSV]) == 0
    res = runner.load(MSSV)
    runner.need_prediction(res, "A")
    assert res["predictions"]["A"]["sha"] == runner.sha12(text)
    res["predictions"]["A"]["text"] += " đổi nội dung"
    with pytest.raises(ValueError):
        runner.need_prediction(res, "A")
    res = runner.load(MSSV)
    res["A"] = {"time": runner.now()}
    runner.save(res)
    assert runner.main(["predict", "A", text, "--mssv", MSSV]) == 1
    with (runner.RES_DIR / "runs.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 3 and all(row["command"] == "predict A" for row in rows)
    assert all(row["solution_sha"] == runner.solution_sha() for row in rows)


def test_b_and_c_require_lag_chosen_in_a(runner):
    res = runner.load(MSSV)
    with pytest.raises(ValueError):
        runner.chosen_lag(res)
    res["A"] = {"chosen": {"time_source": "stamp", "lag": 0.25}}
    assert runner.chosen_lag(res) == 0.25
    res["A"] = {"chosen": {"time_source": "arrival", "lag": 0.4}}
    assert runner.chosen_lag(res) == 0.15


def test_reveal_requires_older_diagnosis_from_same_solution(runner):
    assert runner.main(["reveal", "--mssv", MSSV]) == 1
    assert not runner.RESULTS.exists()
    res = runner.load(MSSV)
    future = (dt.datetime.now().astimezone() + dt.timedelta(days=1)).isoformat()
    res["diagnose"] = dict(time=future, solution_sha=runner.solution_sha(), lag=0.15, rows=[])
    with pytest.raises(ValueError):
        runner.run_reveal(res)
    res["diagnose"]["time"] = (dt.datetime.now().astimezone() - dt.timedelta(days=1)).isoformat()
    res["diagnose"]["solution_sha"] = "đã thay đổi"
    with pytest.raises(ValueError):
        runner.run_reveal(res)
    assert "reveal" not in res


def test_results_identity_rejects_other_student_or_seed_tampering(runner):
    res = runner.load(MSSV)
    runner.save(res)
    with pytest.raises(ValueError):
        runner.load("2024002")
    res["seeds"]["eval"][0] += 1
    runner.save(res)
    with pytest.raises(ValueError):
        runner.load(MSSV)
    assert json.loads(runner.RESULTS.read_text())["mssv"] == MSSV


def test_public_c_results_hide_post_fix_metrics_until_reveal(runner):
    import copy
    rows = [dict(split=split, seed=seed, lag=.15, refine_tau=True, diagnosis=dict(sensor="radar", type="bias"),
                 pre_rmse_pos=2.0, rmse_pos=0.8, HOTA=0.6, correct=True, onset_error=0.3)
            for split, seed in (("tuning", 1), ("eval", 2))]
    output = dict(chosen=dict(refine_tau=True), rows=rows)
    original = copy.deepcopy(output)
    public = runner.public_experiment("C", output, revealed=False)
    assert public["chosen"] == output["chosen"] and public["rows"][0] == rows[0]
    forbidden = {"rmse_pos", "HOTA", "correct", "onset_error"}
    assert forbidden.isdisjoint(public["rows"][1])
    assert public["rows"][1]["pre_rmse_pos"] == 2.0 and public["rows"][1]["diagnosis"] == rows[1]["diagnosis"]
    assert output == original
    assert runner.public_experiment("C", output, revealed=True) == output
    assert runner.public_experiment("A", output, revealed=False) == output


def diagnosis_artifact(runner):
    res = runner.load(MSSV)
    base = dt.datetime.now().astimezone() - dt.timedelta(seconds=10)
    times = [(base + dt.timedelta(seconds=i)).isoformat() for i in range(4)]
    text = "Trong mô phỏng 2D, innovation radar lệch đều sau onset nên GLR bias sẽ vượt ngưỡng."
    pred_sha = runner.sha12(text)
    res["predictions"]["C"] = dict(text=text, sha=pred_sha, time=times[0])
    rows = [dict(seed=s, split="tuning", lag=.15, refine_tau=r, rmse_pos=1.0 + r)
            for s in res["seeds"]["tuning"] for r in (False, True)]
    chosen = ex.choose(rows, ex.C_KEYS, "rmse_pos")
    rows += [dict(seed=s, split="eval", lag=.15, **chosen, rmse_pos=1.0) for s in res["seeds"]["eval"]]
    res["C"] = dict(chosen=chosen, rows=rows, prediction_sha=pred_sha,
                    solution_sha=runner.solution_sha(), attempt=1, time=times[1])
    res["diagnose"] = dict(time=times[2], solution_sha=runner.solution_sha(), prediction_sha=pred_sha, lag=.15,
                           rows=[dict(seed=s, sensor=None) for s in res["seeds"]["eval"]])
    res["reveal"] = dict(time=times[3], diagnosis_time=times[2], rows=runner.reveal_rows(res["seeds"]["eval"]))
    runner.write_csv("C", rows)
    return res


def capture_checks(monkeypatch, verify):
    observed = []
    original_check = verify.check

    def capture(name, ok, detail=""):
        observed.append((name, bool(ok)))
        return original_check(name, ok, detail)

    monkeypatch.setattr(verify, "check", capture)
    return observed


def test_verifier_rejects_reveal_onset_tampering_against_simulator_truth(runner, monkeypatch):
    import copy
    import verify

    res = diagnosis_artifact(runner)
    observed = capture_checks(monkeypatch, verify)
    # A/B được bỏ để bài kiểm tra này chỉ tạo artifact C, không chạy thí nghiệm dài.
    verify.check_results(res, MSSV)
    assert [(n, ok) for n, ok in observed if n.startswith("Reveal")] == [("Reveal khớp ground truth mô phỏng 2D", True)]
    tampered = copy.deepcopy(res)
    tampered["reveal"]["rows"][0]["fault"]["onset"] += .1
    observed.clear()
    verify.check_results(tampered, MSSV)
    assert [(n, ok) for n, ok in observed if n.startswith("Reveal")] == [("Reveal khớp ground truth mô phỏng 2D", False)]


def test_verifier_csv_accepts_redacted_eval_blanks_and_rejects_changed_cell(runner, monkeypatch):
    import verify

    res = diagnosis_artifact(runner)
    del res["reveal"]
    res["C"] = runner.public_experiment("C", res["C"], revealed=False)
    runner.write_csv("C", res["C"]["rows"])
    path = runner.RES_DIR / "C.csv"
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        fields, csv_rows = reader.fieldnames, list(reader)
    assert all(row["rmse_pos"] == "" for row in csv_rows if row["split"] == "eval")
    observed = capture_checks(monkeypatch, verify)
    verify.check_results(res, MSSV)
    assert [(n, ok) for n, ok in observed if n == "CSV C khớp JSON"] == [("CSV C khớp JSON", True)]
    csv_rows[0]["rmse_pos"] = "999.0"
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(csv_rows)
    observed.clear()
    verify.check_results(res, MSSV)
    assert [(n, ok) for n, ok in observed if n == "CSV C khớp JSON"] == [("CSV C khớp JSON", False)]
