"""Kiểm chứng nhánh AV (mô phỏng 2D): test, quy trình, CSV, seed và chạy lại số liệu."""
from __future__ import annotations
import argparse
import csv
import datetime as dt
import json
import math
import re
import subprocess
import sys
import run_lab as R

# Hiệu chuẩn bằng calibration/av_calibrate.py: giá trị tệ nhất của lời giải coach
# (4 seed eval × 5 seed nhiễu), nới 25 % (điểm × 0,8; sai số × 1,25), làm tròn 3 chữ số về phía dễ.
# Chẩn đoán lấy 0,75 (đúng 3/4 seed): 0,8 rơi giữa hai bậc 0,75 và 1,0 nên sẽ đòi đúng cả 4 seed.
# HOTA và IDF1 chỉ kiểm, không cộng điểm rubric. NIS/dof giữ dải lý thuyết.
THRESHOLDS = {'rmse_pos': 0.894, 'mota': 0.677, 'HOTA': 0.560, 'IDF1': 0.703, 'nis_in_band': 0.762,
              'nees_in_band': 0.540, 'fde6': 1.775, 'diagnosis_accuracy': 0.75}
NIS_BAND = (0.6, 1.6)
SCORES = {'mota', 'HOTA', 'IDF1', 'nis_in_band', 'nees_in_band', 'diagnosis_accuracy'}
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


def select(name, tuning):
    from av_lab.experiments import choose, choose_b, A_KEYS, C_KEYS
    if name == 'B':
        return choose_b(tuning)
    return choose(tuning, A_KEYS if name == 'A' else C_KEYS, 'rmse_pos')


def grid(name, res, tuning, ev, expected):
    """Lưới tuning đầy đủ, eval mỗi seed đúng một lần."""
    from av_lab.experiments import A_SETTINGS, C_SETTINGS, MODELS, P_STARS
    seeds = res['seeds']['tuning']
    if name == 'A':
        want = {(s, a['time_source'], a['lag']) for s in seeds for a in A_SETTINGS}
        have = [(r['seed'], r['time_source'], r['lag']) for r in tuning]
    elif name == 'B':
        want = set(seeds)
        have = [r['seed'] for r in tuning]
        check('TN B đủ mô hình và ngưỡng phanh', all(
            [p['model'] for p in r['predictions']] == list(MODELS) for r in tuning + ev)
            and all([b['p_star'] for b in r['brake']] == list(P_STARS) for r in tuning)
            and all([b['p_star'] for b in r['brake']] == [r['p_star']] for r in ev))
        check('TN B có mẫu dự đoán cho mỗi mô hình và seed',
              all(r['predictions'] and all(p.get('n_pred', 0) > 0 for p in r['predictions'])
                  for r in tuning + ev))
    else:
        want = {(s, c['refine_tau']) for s in seeds for c in C_SETTINGS}
        have = [(r['seed'], r['refine_tau']) for r in tuning]
    eval_have = [r['seed'] for r in ev]
    return set(have) == want and len(have) == len(want) and set(eval_have) == expected and len(eval_have) == len(expected)


def check_csv(name, rows):
    path = R.RES_DIR / f'{name}.csv'
    if not check(f'CSV {name} tồn tại', path.exists()):
        return
    with path.open(newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f); got = list(reader)
    cols = sorted({k for row in rows for k in row})
    expected_csv = [{k: str(json.dumps(row.get(k, ''), ensure_ascii=False, sort_keys=True)
                          if isinstance(row.get(k), (dict, list)) else
                          ('' if row.get(k) is None else row.get(k, '')))
                     for k in cols} for row in rows]
    check(f'CSV {name} khớp JSON', reader.fieldnames == cols and got == expected_csv)


def check_results(res, mssv):
    from av_lab.experiments import aggregate, lag_from
    check('Danh tính và seed mô phỏng 2D', res.get('lab') == 'day24-av' and res.get('code') == R.CODE
          and res.get('mssv') == mssv and res.get('seeds') == R.seeds_for(mssv))
    lag = lag_from(res['A']['chosen']) if 'A' in res else None
    for name in R.SECTIONS:
        if not check(f'TN {name} tồn tại', name in res):
            continue
        section = res[name]
        pred = res.get('predictions', {}).get(name, {})
        check(f'Dự đoán {name} đủ dài, hash và thứ tự đúng', len(pred.get('text', '')) >= R.MIN_PREDICTION_CHARS
              and pred.get('sha') == R.sha12(pred['text']) == section.get('prediction_sha')
              and dt.datetime.fromisoformat(pred['time']) < dt.datetime.fromisoformat(section['time']))
        rows = section['rows']
        tuning = [r for r in rows if r['split'] == 'tuning']
        ev = [r for r in rows if r['split'] == 'eval']
        selected = select(name, tuning)
        check(f'TN {name} chọn đúng trên tuning', selected == section['chosen'])
        expected = set(res['seeds']['eval'])
        check(f'TN {name} eval đúng seed/cấu hình', {r['seed'] for r in ev} == expected
              and all(all(r[k] == v for k, v in selected.items()) for r in ev))
        if name != 'A' and lag is not None:
            check(f'TN {name} dùng lag đã chốt ở A', all(r['lag'] == lag for r in rows), f'lag = {lag}')
        check(f'TN {name} đủ lưới tuning, không trùng hay thiếu eval', grid(name, res, tuning, ev, expected))
        check(f'TN {name} fingerprint và attempt', section.get('solution_sha') == R.solution_sha()
              and isinstance(section.get('attempt'), int) and section['attempt'] > 0)
        check_csv(name, rows)
    diagnosis = res.get('diagnose')
    if check('Có diagnose trước reveal', isinstance(diagnosis, dict)):
        check('Diagnose đúng seed, lag và fingerprint',
              [r['seed'] for r in diagnosis['rows']] == res['seeds']['eval']
              and diagnosis['solution_sha'] == R.solution_sha()
              and (lag is None or diagnosis.get('lag') == lag)
              and diagnosis.get('prediction_sha') == res.get('C', {}).get('prediction_sha'))
        if 'reveal' in res:
            check('Diagnose cũ hơn reveal và bản ghi không đổi',
                  dt.datetime.fromisoformat(diagnosis['time']) < dt.datetime.fromisoformat(res['reveal']['time'])
                  and res['reveal'].get('diagnosis_time') == diagnosis['time'])
            check('Reveal khớp ground truth mô phỏng 2D',
                  close(res['reveal'].get('rows'), R.reveal_rows(res['seeds']['eval'])))
    if all(k in res for k in R.SECTIONS):
        metrics = aggregate(res)
        if 'reveal' in res or 'nis_mean' in metrics:
            lo, hi = NIS_BAND
            check_threshold('NIS/dof', metrics.get('nis_mean'), lo, min_score=True, upper=hi)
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
    if 'A' in commands:
        check('Nhật ký A chạy trước B và C', all(n not in commands or commands.index('A') < commands.index(n) for n in 'BC'))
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
    from av_lab.experiments import run_experiment, lag_from
    lag = lag_from(res['A']['chosen'])
    for name in R.SECTIONS:
        print(f'[INFO] Đang chạy lại TN {name}…', flush=True)
        out = run_experiment(name, res['seeds'], lag=0.15 if name == 'A' else lag)
        actual = R.public_experiment(name, out, 'reveal' in res)
        saved = {k: v for k, v in res[name].items() if k not in BOOK}
        check(f'Chạy lại TN {name}, dung sai {TOL}', close(saved, R.clean(actual)))
    actual = R.diagnoses_for(res['seeds']['eval'], res['diagnose']['lag'])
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
