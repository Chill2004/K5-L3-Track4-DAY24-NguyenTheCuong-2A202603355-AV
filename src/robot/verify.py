"""Kiểm chứng mô phỏng 2D: test, quy trình, CSV, seed và chạy lại số liệu."""
from __future__ import annotations
import argparse
import csv
import datetime as dt
import json
import math
import re
import subprocess
import sys
import run_all as R

# Hiệu chuẩn bằng calibration/robot_calibrate.py: giá trị tệ nhất của lời giải coach
# (4 seed eval × 5 seed nhiễu), nới 25 %.
THRESHOLDS = {'ate': 0.093, 'nees_in_band': 0.211, 'nis_in_band': 0.743, 'fde': 2.248, 'HOTA': 0.204, 'IDF1': 0.207, 'diagnosis_accuracy': 0.4, 'detection_delay': 19.477, 'false_alarms_per_min': 4.006}
SCORES = {'nees_in_band', 'nis_in_band', 'HOTA', 'IDF1', 'diagnosis_accuracy'}
TOL = 1e-4
BOOK = {'time', 'solution_sha', 'attempt', 'prediction_sha'}
checks = []


def check(name, ok, detail=''):
    checks.append(bool(ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f' — {detail}' if detail else ''), flush=True)
    return bool(ok)


def check_threshold(key, value, limit, *, min_score=False, upper=None):
    name = f'Ngưỡng {key}'
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
        check(name, False, 'Chỉ số phải là số hữu hạn')
        return
    ok = value >= limit if min_score else value <= limit
    if upper is not None:
        ok = ok and value <= upper
    bound = f'[{limit}, {upper}]' if upper is not None else f'{"≥" if min_score else "≤"} {limit}'
    detail = f'{value:.5f} / {bound}'
    if ok:
        check(name, True, detail)
    else:
        print(f'[WARN] {name} — {detail}', flush=True)


def close(a, b):
    """So sánh đầy đủ schema và số liệu, sai số tuyệt đối 1e-4."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(close(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(close(x, y) for x, y in zip(a, b))
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isfinite(a) and math.isfinite(b) and abs(a - b) <= TOL
    return a == b


def check_results(res, mssv):
    from robot_lab.experiments import choose, aggregate, OFFSETS, POSE_MODES, SIGMAS, METHODS, dataset
    check('Danh tính và seed mô phỏng 2D', res.get('lab') == 'day24-robot' and res.get('code') == R.CODE
          and res.get('mssv') == mssv and res.get('seeds') == R.seeds_for(mssv))
    keys = {'A': (('mode', 'use_gyro'), 'ate'), 'B': (('sigma_a',), 'fde'), 'C': (('method', 'h'), 'loss')}
    for name in R.SECTIONS:
        if not check(f'TN {name} tồn tại', name in res):
            continue
        section = res[name]
        pred = res.get('predictions', {}).get(name, {})
        check(f'Dự đoán {name} đủ dài, hash và thứ tự đúng', len(pred.get('text', '')) >= 40
              and pred.get('sha') == R.sha12(pred['text']) == section.get('prediction_sha')
              and dt.datetime.fromisoformat(pred['time']) < dt.datetime.fromisoformat(section['time']))
        rows = section['rows']
        tuning = [r for r in rows if r['split'] == 'tuning']
        ev = [r for r in rows if r['split'] == 'eval']
        selected = choose(tuning, *keys[name])
        check(f'TN {name} chọn đúng trên tuning', selected == section['chosen'])
        expected = set(res['seeds']['eval'])
        check(f'TN {name} eval đúng seed/cấu hình', {r['seed'] for r in ev} == expected
              and all(all(r[k] == v for k, v in selected.items()) for r in ev))
        if name == 'A':
            want = {(s, o, m, g) for s in res['seeds']['tuning'] for o in OFFSETS for m in POSE_MODES for g in (False, True)}
            have = [(r['seed'], r['offset'], r['mode'], r['use_gyro']) for r in tuning]
            eval_have = [(r['seed'], r['offset']) for r in ev]
            eval_want = {(s, o) for s in expected for o in OFFSETS}
        elif name == 'B':
            want = {(s, sigma) for s in res['seeds']['tuning'] for sigma in SIGMAS}
            have = [(r['seed'], r['sigma_a']) for r in tuning]
            eval_have = [r['seed'] for r in ev]; eval_want = expected
            check('TN B đủ loại/horizon/mô hình và hai luật dừng', all(
                {(p['model'], p['kind'], p['horizon']) for p in r['predictions']} ==
                {(m, k, h) for m in ('cv', 'ctrv', 'static') for k in ('cv', 'ctrv', 'walk_stop', 'random_walk') for h in (1., 2., 3.)}
                and {(s['C'], s['rule']) for s in r['stops']} ==
                {(C, rule) for C in (.1, 1.2) for rule in ('worst_case', 'predictive')}
                and set(r['coverage']) == {'cv_right', 'cv_wrong'} for r in rows))
        else:
            want = {(s, m, h) for s in res['seeds']['tuning'] for m in METHODS for h in (4., 5.)}
            have = [(r['seed'], r['method'], r['h']) for r in tuning]
            eval_have = [r['seed'] for r in ev]; eval_want = expected
        check(f'TN {name} đủ lưới tuning, không trùng hay thiếu eval', set(have) == want and len(have) == len(want)
              and set(eval_have) == eval_want and len(eval_have) == len(eval_want))
        check(f'TN {name} fingerprint và attempt', section.get('solution_sha') == R.solution_sha()
              and isinstance(section.get('attempt'), int) and section['attempt'] > 0)
        path = R.RES_DIR / f'{name}.csv'
        if check(f'CSV {name} tồn tại', path.exists()):
            with path.open(newline='', encoding='utf-8') as f:
                reader = csv.DictReader(f); got = list(reader)
            cols = sorted({k for row in rows for k in row})
            expected_csv = [{k: str(json.dumps(row.get(k, ''), ensure_ascii=False, sort_keys=True)
                                  if isinstance(row.get(k), (dict, list)) else
                                  ('' if row.get(k) is None else row.get(k, '')))
                             for k in cols} for row in rows]
            check(f'CSV {name} khớp JSON', reader.fieldnames == cols and got == expected_csv)
    diagnosis = res.get('diagnose')
    if check('Có diagnose trước reveal', isinstance(diagnosis, dict)):
        check('Diagnose đúng seed và fingerprint', {r['seed'] for r in diagnosis['rows']} == set(res['seeds']['eval'])
              and len(diagnosis['rows']) == 4 and diagnosis['solution_sha'] == R.solution_sha()
              and diagnosis.get('prediction_sha') == res['C']['prediction_sha'])
        if 'reveal' in res:
            check('Diagnose cũ hơn reveal và bản ghi không đổi',
                  dt.datetime.fromisoformat(diagnosis['time']) < dt.datetime.fromisoformat(res['reveal']['time'])
                  and res['reveal'].get('diagnosis_time') == diagnosis['time'])
            actual_reveal = [{'seed': seed, 'fault': dataset(int(seed))[1]['fault']} for seed in res['seeds']['eval']]
            check('Reveal khớp ground truth mô phỏng 2D', close(res['reveal'].get('rows'), R.clean(actual_reveal)))
    if all(k in res for k in R.SECTIONS):
        metrics = aggregate(res)
        for key, limit in THRESHOLDS.items():
            if key not in metrics:
                if 'reveal' in res:
                    check(f'Ngưỡng {key}', False, 'Thiếu chỉ số eval sau reveal')
                else:
                    print(f'[INFO] {key}: chỉ chấm eval sau reveal trong mô phỏng 2D')
                continue
            check_threshold(key, metrics[key], limit, min_score=key in SCORES)


def check_submission(res, mssv):
    check('Đã reveal sau chẩn đoán', isinstance(res.get('reveal'), dict))
    reports_dir = R.HERE.parents[1] / 'report' / 'individual'
    pattern = re.compile(rf'{re.escape(mssv)}_[A-Za-z]+\.md')
    reports = [path for path in reports_dir.glob(f'{mssv}_*.md')
               if pattern.fullmatch(path.name) and path.is_file()]
    check('Có đúng một báo cáo cá nhân theo MSSV',
          len(reports) == 1 and bool(reports[0].read_text(encoding='utf-8-sig').strip()),
          f'report/individual/{mssv}_HoTen.md')


def check_runs(res):
    path = R.RES_DIR / 'runs.csv'
    if not check('Nhật ký runs.csv tồn tại', path.exists()):
        return
    columns, rows = R.read_runs(path)
    if columns != R.RUNS_COLS:
        check('Nhật ký đúng cột và tăng thời gian', False, 'Sai tiêu đề runs.csv')
        return
    times = [dt.datetime.fromisoformat(r['time']) for r in rows]
    check('Nhật ký đúng cột và tăng thời gian', all(a <= b for a, b in zip(times, times[1:])))
    successes = [r for r in rows if r['outcome'].startswith('ok')]
    commands = [r['command'] for r in successes]
    for name in R.SECTIONS:
        first = commands.index(name) if name in commands else -1
        preds = [i for i, c in enumerate(commands) if c == f'predict {name}']
        check(f'Nhật ký predict {name} trước mọi lần chạy', bool(preds) and first >= 0 and max(preds) < first)
        hits = [r for r in successes if r['command'] == name]
        check(f'Nhật ký {name} khớp attempt/hash', bool(hits) and len(hits) == res[name]['attempt']
              and hits[-1]['solution_sha'] == res[name]['solution_sha'])
    if 'reveal' in res or 'reveal' in commands:
        ordered = (
            'diagnose' in commands and 'reveal' in commands
            and commands.index('diagnose') < commands.index('reveal')
            and commands.count('diagnose') == res['diagnose']['attempt']
            and commands.count('reveal') == res['reveal']['attempt']
        )
        if check('Nhật ký diagnose trước reveal', ordered):
            commits = dict.fromkeys(row['commit'] for row in successes if row['command'] == 'reveal')
            try:
                for commit in commits:
                    R.diagnosis_commit(res, revision=commit)
            except ValueError as error:
                check('Commit chẩn đoán trước reveal', False, str(error))
            else:
                check('Commit chẩn đoán trước reveal', True)


def rerun(res):
    from robot_lab.experiments import run_experiment, dataset, diagnostic_signals
    from robot_lab.solution import diagnose
    for name in R.SECTIONS:
        print(f'[INFO] Đang chạy lại TN {name}…', flush=True)
        actual = R.public_experiment(name, run_experiment(name, res['seeds']), 'reveal' in res)
        saved = {k: v for k, v in res[name].items() if k not in BOOK}
        check(f'Chạy lại TN {name}, dung sai {TOL}', close(saved, actual))
    actual = [{'seed': seed, **R.clean(diagnose(diagnostic_signals(dataset(int(seed))[0]), **res['C']['chosen']))}
              for seed in res['seeds']['eval']]
    check('Chạy lại diagnose không dùng ground truth', close(res['diagnose']['rows'], actual))


def main(argv=None):
    checks.clear()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mssv', required=True); p.add_argument('--rerun', action='store_true')
    args = p.parse_args(argv)
    try:
        with R.exclusive_run(R.RES_DIR.parent):
            verify(args)
    except (ValueError, KeyError, TypeError, OSError, IndexError, NotImplementedError) as e:
        check('Cấu trúc và chạy lại kết quả', False, str(e))
    print(f'{sum(checks)}/{len(checks)} mục PASS')
    return 0 if all(checks) else 1


def verify(args):
    mssv = R.check_mssv(args.mssv)
    res = R.load(mssv)
    check_submission(res, mssv)
    check_results(res, mssv)
    check_runs(res)
    if all(checks):
        result = subprocess.run(
            [sys.executable, '-X', 'utf8', '-m', 'pytest', '-q', '-p', 'no:cacheprovider', 'tests'],
            cwd=R.HERE, capture_output=True, encoding='utf-8',
        )
        summary = result.stdout.strip().splitlines()
        check('pytest TODO; bonus được skip', result.returncode == 0,
              summary[-1] if summary else result.stderr)
    if args.rerun and all(checks):
        rerun(res)


if __name__ == '__main__':
    sys.exit(main())
