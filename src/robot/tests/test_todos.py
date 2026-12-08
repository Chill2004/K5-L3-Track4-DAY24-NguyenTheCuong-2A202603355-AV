"""Kiểm toán, mô phỏng 2D và quy trình của nhánh robot.

Mỗi test_todoN gọi trực tiếp lời giải: starter phải FAIL cho TODO chưa làm.
Chạy riêng một nhóm: python -m pytest -q tests -k todo4.
"""
import importlib.util
import csv
import datetime as dt
import json
import math
import os
from pathlib import Path

import numpy as np
import pytest

from robot_lab import experiments as ex
from robot_lab import solution as sol
from robot_lab.scaffold import Tracker
from robot_lab.world import simulate, student_seed, wrap


def bonus(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except NotImplementedError:
        pytest.skip("bonus chưa làm")


def assert_covariance(P):
    assert np.isfinite(P).all()
    np.testing.assert_allclose(P, P.T, atol=1e-11)
    assert np.linalg.eigvalsh(P).min() >= -1e-12


def test_todo1_predict_matches_odometry_jacobians_and_preserves_inputs():
    x = np.array([1.0, 2.0, 0.7])
    P = np.array([[.2, .01, .02], [.01, .3, -.01], [.02, -.01, .1]])
    cov = np.array([[.04, .003], [.003, .01]])
    x0, P0, cov0 = x.copy(), P.copy(), cov.copy()
    ds, dtheta = .8, -.4
    xp, Pp = sol.ekf_predict(x, P, ds, dtheta, cov)
    c, s = math.cos(x[2]), math.sin(x[2])
    F = np.array([[1, 0, -ds*s], [0, 1, ds*c], [0, 0, 1]])
    G = np.array([[c, 0], [s, 0], [0, 1]])
    np.testing.assert_allclose(xp, x + [ds*c, ds*s, dtheta], atol=1e-12)
    np.testing.assert_allclose(Pp, F @ P @ F.T + G @ cov @ G.T, atol=2e-9)
    for current, original in [(x, x0), (P, P0), (cov, cov0)]:
        np.testing.assert_array_equal(current, original)
    assert_covariance(Pp)


def test_todo1_motion_noise_grows_and_heading_wraps():
    x, P = np.array([0., 0., math.pi-.01]), np.eye(3)*.01
    y, Q = sol.ekf_predict(x, P, 0., .05)
    assert -math.pi <= y[2] < math.pi
    assert y[2] == pytest.approx(-math.pi+.04)
    _, Q1 = sol.ekf_predict(np.zeros(3), np.zeros((3, 3)), .1, .01)
    _, Q2 = sol.ekf_predict(np.zeros(3), np.zeros((3, 3)), .8, .4)
    assert np.trace(Q2) > np.trace(Q1) > 0
    assert_covariance(Q)
    assert_covariance(Q2)


def test_todo2_beacon_update_matches_joseph_and_wrapped_innovation():
    x = np.array([1., 2., math.pi-.02])
    P = np.diag([.3, .2, .1])
    beacon = np.array([4., 6.])
    dx, dy = beacon-x[:2]
    q, r = dx*dx+dy*dy, math.hypot(dx, dy)
    zhat = np.array([r, wrap(math.atan2(dy, dx)-x[2])])
    z = zhat + [.2, 2*math.pi+.04]
    R = np.diag([.01, .002])
    y, Py, nu, S = sol.beacon_update(x, P, z, beacon, R)
    H = np.array([[-dx/r, -dy/r, 0], [dy/q, -dx/q, -1]])
    expected_S = H @ P @ H.T + R
    K = np.linalg.solve(expected_S, H @ P).T
    expected_nu = np.array([.2, .04])
    expected_x = x + K @ expected_nu
    expected_x[2] = wrap(expected_x[2])
    A = np.eye(3)-K @ H
    np.testing.assert_allclose(nu, expected_nu, atol=1e-12)
    np.testing.assert_allclose(S, expected_S, atol=1e-12)
    np.testing.assert_allclose(y, expected_x, atol=1e-12)
    np.testing.assert_allclose(Py, A @ P @ A.T + K @ R @ K.T, atol=1e-11)
    assert_covariance(Py)
    assert np.trace(Py) < np.trace(P)


def test_todo2_nis_nees_use_full_covariance():
    v, C = np.array([2., -1.]), np.array([[2., .4], [.4, .7]])
    assert sol.nis_statistic(v, C) == pytest.approx(v @ np.linalg.solve(C, v))
    error = np.array([.3, -.2, .1])
    P = np.array([[.2, .03, .01], [.03, .1, -.01], [.01, -.01, .05]])
    assert sol.nees_statistic(error, P) == pytest.approx(error @ np.linalg.solve(P, error))
    assert sol.nis_statistic(np.zeros(2), C) == pytest.approx(0.)


def test_todo2_repeated_wrap_updates_keep_covariance_positive():
    x, P = np.array([0., 0., math.pi-.001]), np.eye(3)
    R = np.diag([.01, 1e-5])
    for i in range(200):
        z = [3., -math.pi + .002*(-1)**i]
        x, P, nu, S = sol.beacon_update(x, P, z, [3., 0.], R)
        assert abs(nu[1]) < .1
        assert -math.pi <= x[2] < math.pi
        assert_covariance(P)
        assert_covariance(S)


def test_todo3_gyro_integrates_rate_and_keeps_wheel_distance():
    odom = [dict(t=(i+1)*.02, dt=.02, ds=.01, dtheta=.09,
                 cov=np.diag([1e-4, 2e-3])) for i in range(10)]
    gyro = dict(t=np.arange(21)*.01, rate=np.full(21, -.4), variance=.002)
    out = sol.fuse_gyro(odom, gyro, use_gyro=True)
    assert len(out) == len(odom)
    assert sum(o["dtheta"] for o in out) == pytest.approx(-.4*.2, abs=1e-10)
    for old, new in zip(odom, out):
        assert new["t"] == old["t"] and new["ds"] == old["ds"]
        assert new["dtheta"] == pytest.approx(-.008)
        assert_covariance(new["cov"])
        assert old["dtheta"] == .09


def test_todo3_odometry_only_is_exact_and_does_not_alias():
    odom = [dict(t=.02, dt=.02, ds=.1, dtheta=.03, cov=np.eye(2)*.002)]
    gyro = dict(t=np.array([0., .01, .02]), rate=np.ones(3), variance=.001)
    out = sol.fuse_gyro(odom, gyro, use_gyro=False)
    assert out[0]["dtheta"] == .03 and out[0]["ds"] == .1
    out[0]["cov"][0, 0] = 99.
    assert odom[0]["cov"][0, 0] == .002


def test_todo4_interpolates_position_and_shortest_heading_arc():
    times = np.array([0., 1., 2.])
    poses = np.array([[0., 1., math.radians(179)],
                      [2., 3., math.radians(-179)], [4., 5., math.radians(-177)]])
    out = sol.interpolate_pose(times, poses, .5)
    np.testing.assert_allclose(out[:2], [1., 2.])
    assert abs(abs(out[2])-math.pi) < 1e-12
    np.testing.assert_allclose(sol.interpolate_pose(times, poses, .2, nearest=True), poses[0])
    np.testing.assert_allclose(sol.interpolate_pose(times, poses, -1.), poses[0])
    np.testing.assert_allclose(sol.interpolate_pose(times, poses, 3.), poses[-1])


def test_todo4_estimates_scan_offset_from_measurements_only():
    # Cần đoạn quay để offset thời gian quan sát được, không chỉ đoạn thẳng.
    data, _ = simulate(24, duration=30., fault=False, base_offset=.12)
    assert "truth" not in data and "base_offset" not in data and "fault" not in data
    estimate = sol.estimate_time_offset(data, taus=np.linspace(0., .2, 11))
    assert abs(estimate-.12) <= .05


def test_todo5_global_assignment_rectangular_gate_and_unmatched():
    cost = np.array([[1., 2., 90.], [1.1, 9., 90.], [90., 90., 90.]])
    pairs, rows, cols = sol.gate_and_associate(cost)
    assert set(map(tuple, pairs)) == {(0, 1), (1, 0)}
    assert set(rows) == {2} and set(cols) == {2}
    rectangular = np.array([[1., 90., 90.], [90., 2., 90.]])
    p, r, c = sol.gate_and_associate(rectangular)
    assert set(map(tuple, p)) == {(0, 0), (1, 1)}
    assert not len(r) and set(c) == {2}
    np.testing.assert_array_equal(cost, [[1., 2., 90.], [1.1, 9., 90.], [90., 90., 90.]])


@pytest.mark.parametrize("shape", [(0, 0), (0, 3), (2, 0), (2, 3)])
def test_todo5_empty_or_all_rejected_stay_unmatched(shape):
    pairs, rows, cols = sol.gate_and_associate(np.full(shape, 20.))
    assert len(pairs) == 0
    assert set(rows) == set(range(shape[0])) and set(cols) == set(range(shape[1]))


def test_todo6_cv_static_and_ctrv_closed_form():
    x = np.array([1., 2., 1.2, -.5])
    times = np.array([0., .5, 1., 2., 3.])
    expected = x[:2] + times[:, None]*x[2:]
    np.testing.assert_allclose(sol.predict_cv(x, times), expected)
    np.testing.assert_allclose(sol.predict_static(x, times), np.tile(x[:2], (len(times), 1)))
    np.testing.assert_allclose(sol.predict_ctrv(x, times, omega=0.), expected, atol=1e-10)
    omega = .6
    a = omega*times
    arc = np.column_stack((x[0]+(x[2]*np.sin(a)+x[3]*(np.cos(a)-1))/omega,
                           x[1]+(x[2]*(1-np.cos(a))+x[3]*np.sin(a))/omega))
    np.testing.assert_allclose(sol.predict_ctrv(x, times, omega=omega), arc, atol=1e-10)
    np.testing.assert_allclose(sol.predict_ctrv(x, times, omega=1e-10), expected, atol=1e-8)


def test_todo6_turn_rate_crosses_angle_wrap():
    omega = .4
    times = np.arange(8)*.1
    angles = 3.05 + omega*times
    history = [(t, np.array([0., 0., math.cos(a), math.sin(a)])) for t, a in zip(times, angles)]
    assert sol.estimate_turn_rate(history) == pytest.approx(omega, abs=1e-8)
    assert sol.estimate_turn_rate([]) == pytest.approx(0.)


def test_todo6_metrics_use_endpoint_miss_and_average_displacement():
    pred, gt = np.array([[0., 0.], [3., 4.], [.3, .4]]), np.zeros((3, 2))
    result = sol.prediction_metrics(pred, gt)
    assert result["ade"] == pytest.approx(5.5/3)
    assert result["fde"] == pytest.approx(.5)
    assert not result["miss"]
    pred[-1] = [.3, .401]
    assert sol.prediction_metrics(pred, gt)["miss"]


def test_todo7_whiteness_separates_white_noise_and_correlated_residuals():
    rng = np.random.default_rng(23)
    white = rng.normal(size=4096)
    result = sol.innovation_whiteness(white, max_lag=20)
    assert len(result["autocorrelation"]) == 20
    assert not result["fail"]
    assert result["fraction_outside"] == pytest.approx(result["outside"]/20)
    ar = np.zeros(4096)
    for i in range(1, len(ar)):
        ar[i] = .8*ar[i-1] + white[i]
    result = sol.innovation_whiteness(ar, max_lag=20)
    assert result["fail"] and result["outside"] >= 4
    assert result["autocorrelation"][0] == pytest.approx(.8, abs=.05)


def test_todo7_cusum_recurrence_and_strict_alarm():
    out = sol.cusum([.2, 1., 1., 0., 2.], nu=.5, h=1.)
    np.testing.assert_allclose(out["g"], [0., .5, 1., .5, 2.])
    np.testing.assert_array_equal(out["alarms"], [False, False, False, False, True])


@pytest.mark.parametrize("channel,fault", [("wheel_residual", "wheel_slip"),
                                           ("gyro_residual", "gyro_drift"),
                                           ("time_residual", "lidar_jump")])
@pytest.mark.parametrize("method", ["cusum", "nis"])
def test_todo7_diagnose_identifies_observable_channel_and_onset(channel, fault, method):
    t = np.arange(0., 40., .1)
    rng = np.random.default_rng(9)
    diag = dict(t=t, nis=np.full(len(t), 2.))
    for key in ("wheel_residual", "gyro_residual", "time_residual"):
        diag[key] = rng.normal(0., .01, len(t))
    diag[channel][t >= 20.] += .15
    diag["nis"][t >= 20.] = 15.
    result = sol.diagnose(diag, method=method, h=4.5)
    assert result["fault"] == fault
    assert 19.5 <= result["onset"] <= 24.


def test_todo7_diagnose_clean_run_has_no_alarm():
    t = np.arange(0., 20., .1)
    diag = dict(t=t, nis=np.full(len(t), 2.), wheel_residual=np.zeros(len(t)),
                gyro_residual=np.zeros(len(t)), time_residual=np.zeros(len(t)))
    result = sol.diagnose(diag, method="cusum")
    assert result["fault"] == "none"
    assert result["onset"] is None


def test_todo7_diagnose_detects_gyro_ramp_without_label_input():
    t = np.arange(0., 50., .1)
    rng = np.random.default_rng(6)
    diag = dict(t=t, nis=np.full(len(t), 2.))
    for key in ("wheel_residual", "gyro_residual", "time_residual"):
        diag[key] = rng.normal(0., .001, len(t))
    ramp = .03*np.clip((t-20.)/20., 0., 1.)
    diag["gyro_residual"] += ramp
    diag["nis"] += (ramp/.003)**2
    result = sol.diagnose(diag, method="cusum", h=4.5)
    assert result["fault"] == "gyro_drift"
    assert 20. <= result["onset"] <= 35.


def test_bonus_heading_ci_wraps_and_does_not_claim_independence():
    theta, variance = bonus(sol.ci_heading, math.radians(179), .04,
                           math.radians(-179), .04)
    assert abs(abs(theta)-math.pi) < math.radians(2.01)
    assert variance >= .04-1e-12
    assert variance <= .04+1e-12


def test_bonus_retrodiction_matches_replay_of_delayed_linear_measurement():
    x0 = np.array([0., 1.])
    P0 = np.diag([.5, .2])
    F = np.array([[1., 1.], [0., 1.]])
    Q = np.eye(2)*.01
    H, R, z = np.array([[1., 0.]]), np.array([[.1]]), np.array([.2])
    current_x, current_P = F @ x0, F @ P0 @ F.T+Q
    result_x, result_P = bonus(sol.retrodict, current_x, current_P, z, H, R, F, Q)
    K = np.linalg.solve(H @ P0 @ H.T+R, H @ P0).T
    replay_x = F @ (x0+K @ (z-H @ x0))
    A = np.eye(2)-K @ H
    replay_P = F @ (A @ P0 @ A.T+K @ R @ K.T) @ F.T+Q
    np.testing.assert_allclose(result_x, replay_x, atol=1e-10)
    np.testing.assert_allclose(result_P, replay_P, atol=1e-10)
    assert_covariance(result_P)


def test_bonus_cusum_delay_is_reproducible_and_improves_for_stronger_drift():
    slopes = np.array([.01, .03, .1])
    result = bonus(sol.cusum_delay, slopes, seed=4)
    repeated = bonus(sol.cusum_delay, slopes, seed=4)
    np.testing.assert_array_equal(result["slopes"], slopes)
    np.testing.assert_array_equal(result["delay"], repeated["delay"])
    assert np.all(np.asarray(result["delay"]) >= 0.)
    assert result["delay"][-1] < result["delay"][0]


def assert_nested_equal(a, b):
    if isinstance(a, dict):
        assert set(a) == set(b)
        for key in a:
            assert_nested_equal(a[key], b[key])
    elif isinstance(a, (list, tuple)):
        assert len(a) == len(b)
        for x, y in zip(a, b):
            assert_nested_equal(x, y)
    elif isinstance(a, np.ndarray):
        np.testing.assert_array_equal(a, b)
    else:
        assert a == b


def test_world_sensor_rates_truth_separation_and_determinism():
    a, truth = simulate(17, duration=2., fault=False, noise_seed=2)
    b, truth_b = simulate(17, duration=2., fault=False, noise_seed=2)
    assert_nested_equal(a, b)
    assert_nested_equal(truth, truth_b)
    assert abs(len(a["odom"])-100) <= 1
    assert abs(len(a["gyro"]["t"])-200) <= 1
    assert abs(len(a["scans"])-20) <= 1
    np.testing.assert_allclose(np.diff([r["t"] for r in a["odom"]]), .02, atol=1e-10)
    np.testing.assert_allclose(np.diff(a["gyro"]["t"]), .01, atol=1e-10)
    np.testing.assert_allclose(np.diff([r["t"] for r in a["scans"]]), .1, atol=1e-10)
    assert np.asarray(a["beacons"]).shape == (6, 2)
    assert np.asarray(truth["pedestrians"]).shape[1:] == (4, 4)
    assert len(set(truth["kinds"])) == 4
    assert "fault" not in a and "truth" not in a and "pedestrians" not in a
    assert np.all((truth["pose"][:, :2] >= 0) & (truth["pose"][:, :2] <= 10))
    assert np.all((truth["pedestrians"][:, :, :2] >= 0) & (truth["pedestrians"][:, :, :2] <= 10))
    changed, changed_truth = simulate(17, duration=2., fault=False, noise_seed=3)
    np.testing.assert_array_equal(truth["pose"], changed_truth["pose"])
    assert not np.array_equal(a["gyro"]["rate"], changed["gyro"]["rate"])


def test_student_seed_matches_sha256_and_session_normalization():
    import hashlib
    seed = student_seed(24, "2024001", " cs09 ")
    expected = int.from_bytes(hashlib.sha256(b"AVSIM-LAB-D24:CS09:2024001").digest()[:8], "big")
    assert seed == expected == student_seed(24, "2024001", "CS09")
    assert seed != student_seed(24, "2024002", "CS09")


@pytest.mark.parametrize("kind", ["wheel_slip", "gyro_drift", "lidar_jump"])
def test_world_forced_fault_changes_only_its_sensor_after_onset(kind):
    clean, truth = simulate(31, duration=2., fault=False, base_offset=.1)
    faulty, faulty_truth = simulate(31, duration=2., fault={"type": kind, "onset": .8,
                                                             "scale": 1.1}, base_offset=.1)
    np.testing.assert_array_equal(truth["pose"], faulty_truth["pose"])
    np.testing.assert_array_equal(truth["pedestrians"], faulty_truth["pedestrians"])
    assert faulty_truth["fault"]["type"] == kind
    assert faulty_truth["fault"]["onset"] == .8
    for a, b in zip(clean["odom"], faulty["odom"]):
        expected = a["ds"]*(1.1 if kind == "wheel_slip" and a["t"] >= .8 else 1.)
        assert b["ds"] == pytest.approx(expected, abs=1e-14)
        assert b["dtheta"] == a["dtheta"]
    rate_difference = faulty["gyro"]["rate"]-clean["gyro"]["rate"]
    expected_bias = (.03*np.clip((truth["t"]-.8)/20., 0., 1.)
                     if kind == "gyro_drift" else np.zeros(len(truth["t"])))
    np.testing.assert_allclose(rate_difference, expected_bias, atol=1e-14)
    for i, (a, b) in enumerate(zip(clean["scans"], faulty["scans"])):
        expected_jump = .15 if kind == "lidar_jump" and truth["scan_times"][i] >= .8 else 0.
        assert b["t"]-a["t"] == pytest.approx(expected_jump, abs=1e-14)
        for key in ("z", "beacon_ids", "detections"):
            np.testing.assert_array_equal(a[key], b[key])


@pytest.mark.parametrize("seed", [0, 1, 2024001])
@pytest.mark.parametrize("offset", [0., .1, .2])
def test_world_offset_override_changes_timestamps_without_changing_random_scenario(seed, offset):
    default, truth = simulate(seed, duration=2.)
    overridden, shifted_truth = simulate(seed, duration=2., base_offset=offset)
    assert shifted_truth["base_offset"] == offset
    assert_nested_equal({k: v for k, v in truth.items() if k != "base_offset"},
                        {k: v for k, v in shifted_truth.items() if k != "base_offset"})
    assert_nested_equal({k: v for k, v in default.items() if k != "scans"},
                        {k: v for k, v in overridden.items() if k != "scans"})
    assert len(default["scans"]) == len(overridden["scans"])
    for original, changed in zip(default["scans"], overridden["scans"]):
        assert_nested_equal({k: v for k, v in original.items() if k != "t"},
                            {k: v for k, v in changed.items() if k != "t"})
        assert changed["t"]-original["t"] == pytest.approx(offset-truth["base_offset"], abs=1e-14)


def test_tracker_confirmation_coasting_pruning_and_stable_identity():
    tracker = Tracker(association=sol.gate_and_associate, confirm_hits=3, max_coast=.5)
    R = np.eye(2)*.01
    assert tracker.update(0., np.array([[1., 2.]]), R) == []
    assert tracker.update(.1, np.array([[1.05, 2.]]), R) == []
    tracks = tracker.update(.2, np.array([[1.1, 2.]]), R)
    assert len(tracks) == 1 and tracks[0]["hits"] >= 3
    tid = tracks[0]["id"]
    assert np.asarray(tracks[0]["x"]).shape == (4,)
    assert np.asarray(tracks[0]["P"]).shape == (4, 4)
    assert_covariance(tracks[0]["P"])
    coast = tracker.update(.4, np.empty((0, 2)), R)
    assert len(coast) == 1 and coast[0]["id"] == tid
    assert tracker.update(.8, np.empty((0, 2)), R) == []
    for t in [.9, 1., 1.1]:
        tracks = tracker.update(t, np.array([[1., 2.]]), R)
    assert tracks[0]["id"] != tid


def test_tracker_uses_association_callback_and_drops_old_measurements():
    calls = []

    def association(cost, gate):
        calls.append((cost.copy(), gate))
        return sol.gate_and_associate(cost, gate)

    tracker = Tracker(association=association, confirm_hits=1)
    R = np.eye(2)*.01
    tracks = tracker.update(1., [[1., 2.]], R)
    tracks = tracker.update(1.1, [[1.05, 2.]], R)
    assert calls[-1][0].shape == (1, 1) and calls[-1][1] == 9.21
    before = tracks[0]["x"].copy()
    old = tracker.update(.5, [[9., 9.]], R)
    np.testing.assert_array_equal(old[0]["x"], before)
    assert tracker.dropped == 1
    old[0]["x"][:] = 99.
    np.testing.assert_array_equal(tracker.update(1.1, np.empty((0, 2)), R)[0]["x"], before)


def test_stop_distances_include_fixed_terms_approach_and_three_sigma():
    assert ex.protective_distance() == pytest.approx(1.59)
    assert ex.protective_distance(C=1.2) == pytest.approx(2.69)
    pose = np.zeros(3)
    incoming, outgoing = np.array([5., 0., -1., 0.]), np.array([5., 0., 1., 0.])
    P = np.diag([.01, .04, .04, .09])
    time = .65
    sigma = math.sqrt(P[0, 0]+time*time*P[2, 2])
    fixed = .075+.125+.1+.05
    assert ex.predictive_distance(incoming, P, pose) == pytest.approx(fixed+time+3*sigma)
    assert ex.predictive_distance(outgoing, P, pose) == pytest.approx(fixed+3*sigma)
    assert ex.predictive_distance(incoming, P, pose, C=1.2)-ex.predictive_distance(incoming, P, pose) == pytest.approx(1.1)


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
    assert clear["MOTA"] == pytest.approx(1.-4./6.)
    assert 0 < ex.idf1(frames)["IDF1"] < 1
    exact = [((ids, xy), (ids, xy.copy())) for (ids, xy), _ in frames if len(ids)]
    for metric in (ex.hota, ex.idf1):
        score = metric(exact)
        assert score["HOTA" if metric is ex.hota else "IDF1"] == pytest.approx(1.)


def test_tracking_scoring_retains_all_people_when_tracker_has_no_output(monkeypatch):
    class MissingTracker:
        def __init__(self, **kwargs):
            pass

        def update(self, t, detections, cov):
            return []

    monkeypatch.setattr(ex, "Tracker", MissingTracker)
    data, truth = simulate(8, duration=6., fault=False, base_offset=.1)
    frames, observations = ex.tracking_run(data, truth)
    assert len(frames) > 0 and all(len(hyp[0]) == 0 for _, hyp in frames)
    times = sorted({t for t, _, _, _ in observations})
    assert len(times) >= 2
    assert len(observations) == 4*len(times)
    for t in times:
        rows = [row for row in observations if row[0] == t]
        assert {row[1] for row in rows} == {0, 1, 2, 3}
        assert all(row[2] is None for row in rows)
    assert ex.score_predictions(observations, truth) == []
    stops, coverage = ex.stop_metrics(observations, truth)
    for row in stops:
        assert row["n"] == row["missing_track"] == len(observations)
        assert row["missed_stops"] == 0
        assert row["extra_stops"] == row["n"]-row["danger"]
    assert all(row["n"] == 0 for row in coverage.values())


def test_missing_track_stop_policy_counts_both_dangerous_and_safe_people():
    states = np.array([[.2, 0., 0., 0.], [2., 0., 0., 0.],
                       [.49, 0., 0., 0.], [5., 0., 0., 0.]])
    truth = dict(t=np.array([0., 3.]), pose=np.zeros((2, 3)),
                 pedestrians=np.repeat(states[None], 2, axis=0),
                 kinds=["cv", "ctrv", "walk_stop", "random_walk"])
    observations = [(t, person, None, np.zeros(3)) for t in (0., .5) for person in range(4)]
    stops, coverage = ex.stop_metrics(observations, truth)
    assert {(r["C"], r["rule"]) for r in stops} == {
        (C, rule) for C in (.1, 1.2) for rule in ("worst_case", "predictive")}
    for row in stops:
        assert row["n"] == row["missing_track"] == 8
        assert row["danger"] == 4 and row["extra_stops"] == 4
        assert row["missed_stops"] == 0
    assert all(row["n"] == 0 and row["coverage"] is None for row in coverage.values())


@pytest.fixture
def runner(tmp_path, monkeypatch):
    import run_all
    monkeypatch.setattr(run_all, "RESULTS", tmp_path/"results.json")
    monkeypatch.setattr(run_all, "RES_DIR", tmp_path/"results")
    return run_all


def test_prediction_integrity_requires_prior_text_hash_and_locks_after_result(runner):
    res = runner.load("2024001")
    with pytest.raises(ValueError):
        runner.need_prediction(res, "A")
    assert runner.main(["predict", "A", "quá ngắn", "--mssv", "2024001"]) == 1
    text = "Nội suy pose trong mô phỏng 2D có thể giảm sai lệch khi robot quay."
    assert runner.main(["predict", "A", text, "--mssv", "2024001"]) == 0
    res = runner.load("2024001")
    runner.need_prediction(res, "A")
    assert res["predictions"]["A"]["sha"] == runner.sha12(text)
    res["predictions"]["A"]["text"] += " đổi nội dung"
    with pytest.raises(ValueError):
        runner.need_prediction(res, "A")
    res = runner.load("2024001")
    res["A"] = {"time": runner.now()}
    runner.save(res)
    assert runner.main(["predict", "A", text, "--mssv", "2024001"]) == 1
    with (runner.RES_DIR/"runs.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 3 and all(row["command"] == "predict A" for row in rows)
    assert all(row["solution_sha"] == runner.solution_sha() for row in rows)


def test_reveal_requires_older_diagnosis_from_same_solution(runner):
    assert runner.main(["reveal", "--mssv", "2024001"]) == 1
    assert not runner.RESULTS.exists()
    res = runner.load("2024001")
    future = (dt.datetime.now().astimezone()+dt.timedelta(days=1)).isoformat()
    res["diagnose"] = dict(time=future, solution_sha=runner.solution_sha(), rows=[])
    with pytest.raises(ValueError):
        runner.run_reveal(res)
    res["diagnose"]["time"] = (dt.datetime.now().astimezone()-dt.timedelta(days=1)).isoformat()
    res["diagnose"]["solution_sha"] = "đã thay đổi"
    with pytest.raises(ValueError):
        runner.run_reveal(res)
    assert "reveal" not in res


def test_results_identity_rejects_other_student_or_seed_tampering(runner):
    res = runner.load("2024001")
    runner.save(res)
    with pytest.raises(ValueError):
        runner.load("2024002")
    res["seeds"]["eval"][0] += 1
    runner.save(res)
    with pytest.raises(ValueError):
        runner.load("2024001")
    assert json.loads(runner.RESULTS.read_text())["mssv"] == "2024001"


def test_public_diagnosis_results_hide_eval_truth_scores_until_reveal(runner):
    import copy
    rows = [dict(split=split, seed=seed, method="cusum", h=4.5,
                 diagnosis=dict(fault="gyro_drift", onset=31.), correct=True,
                 delay=6., false_alarms_per_min=0., loss=6.)
            for split, seed in (("tuning", 1), ("eval", 2))]
    output = dict(chosen=dict(method="cusum", h=4.5), rows=rows)
    original = copy.deepcopy(output)
    public = runner.public_experiment("C", output, revealed=False)
    assert public["chosen"] == output["chosen"]
    assert public["rows"][0] == rows[0]
    forbidden = {"correct", "delay", "false_alarms_per_min", "loss"}
    assert forbidden.isdisjoint(public["rows"][1])
    assert public["rows"][1] == {k: v for k, v in rows[1].items() if k not in forbidden}
    assert output == original
    assert runner.public_experiment("C", output, revealed=True) == output
    assert runner.public_experiment("A", output, revealed=False) == output
    assert runner.public_experiment("B", output, revealed=False) == output


def diagnosis_artifact(runner):
    res = runner.load("2024001")
    base = dt.datetime.now().astimezone()-dt.timedelta(seconds=10)
    times = [(base+dt.timedelta(seconds=i)).isoformat() for i in range(4)]
    text = "Trong mô phỏng 2D, residual gyro trôi có thể tích luỹ qua CUSUM."
    pred_sha = runner.sha12(text)
    res["predictions"]["C"] = dict(text=text, sha=pred_sha, time=times[0])
    rows = [dict(seed=seed, split="tuning", method=method, h=h, loss=1.)
            for seed in res["seeds"]["tuning"] for method in ex.METHODS for h in (4., 5.)]
    chosen = ex.choose(rows, ("method", "h"), "loss")
    rows += [dict(seed=seed, split="eval", **chosen, loss=1.) for seed in res["seeds"]["eval"]]
    res["C"] = dict(chosen=chosen, rows=rows, prediction_sha=pred_sha,
                    solution_sha=runner.solution_sha(), attempt=1, time=times[1])
    res["diagnose"] = dict(time=times[2], solution_sha=runner.solution_sha(), prediction_sha=pred_sha,
                           rows=[dict(seed=s, fault="none", onset=None) for s in res["seeds"]["eval"]])
    res["reveal"] = dict(time=times[3], diagnosis_time=times[2], rows=[
        dict(seed=s, fault=runner.clean(ex.dataset(int(s))[1]["fault"])) for s in res["seeds"]["eval"]])
    runner.write_csv("C", rows)
    return res


def test_verifier_rejects_reveal_onset_tampering_against_simulator_truth(runner, monkeypatch):
    import copy
    import verify

    res = diagnosis_artifact(runner)
    observed = []
    original_check = verify.check

    def capture(name, ok, detail=""):
        observed.append((name, bool(ok)))
        return original_check(name, ok, detail)

    monkeypatch.setattr(verify, "check", capture)
    # A/B được bỏ để bài kiểm tra này chỉ tạo artifact C, không chạy thí nghiệm dài.
    verify.check_results(res, "2024001")
    assert [(name, ok) for name, ok in observed if name.startswith("Reveal")] == [
        ("Reveal khớp ground truth mô phỏng 2D", True)]
    tampered = copy.deepcopy(res)
    tampered["reveal"]["rows"][0]["fault"]["onset"] += .1
    observed.clear()
    verify.check_results(tampered, "2024001")
    assert [(name, ok) for name, ok in observed if name.startswith("Reveal")] == [
        ("Reveal khớp ground truth mô phỏng 2D", False)]


def test_verifier_csv_accepts_redacted_eval_blanks_and_rejects_changed_cell(runner, monkeypatch):
    import verify

    res = diagnosis_artifact(runner)
    del res["reveal"]
    res["C"] = runner.public_experiment("C", res["C"], revealed=False)
    runner.write_csv("C", res["C"]["rows"])
    path = runner.RES_DIR/"C.csv"
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        fields, csv_rows = reader.fieldnames, list(reader)
    assert all(row["loss"] == "" for row in csv_rows if row["split"] == "eval")
    observed = []
    original_check = verify.check

    def capture(name, ok, detail=""):
        observed.append((name, bool(ok)))
        return original_check(name, ok, detail)

    monkeypatch.setattr(verify, "check", capture)
    verify.check_results(res, "2024001")
    assert [(name, ok) for name, ok in observed if name == "CSV C khớp JSON"] == [
        ("CSV C khớp JSON", True)]
    csv_rows[0]["loss"] = "999.0"
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(csv_rows)
    observed.clear()
    verify.check_results(res, "2024001")
    assert [(name, ok) for name, ok in observed if name == "CSV C khớp JSON"] == [
        ("CSV C khớp JSON", False)]


def test_hota_matches_track4_original_at_every_alpha(monkeypatch):
    root = os.environ.get("TRACK4_SIM")
    if not root:
        pytest.skip("đặt TRACK4_SIM để đối chiếu nguồn metric Track 4")
    source = Path(root)/"labs/amr_irsim/mot_metrics.py"
    assert source.is_file(), f"không thấy nguồn metric: {source}"
    spec = importlib.util.spec_from_file_location("track4_original_mot_metrics", source)
    original = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(original)
    frames = metric_frames()
    for fn in ("clear_mot", "idf1"):
        assert getattr(ex, fn)(frames) == pytest.approx(getattr(original, fn)(frames), abs=1e-12)
    assert {k: ex.hota(frames)[k] for k in ("HOTA", "DetA", "AssA", "LocA")} == pytest.approx(original.hota(frames), abs=1e-12)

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
