"""Chạy thí nghiệm mô phỏng 2D; ghi dự đoán trước khi thấy kết quả A/B/C."""
from __future__ import annotations
import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path
import numpy as np
from robot_lab.world import student_seed

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from day24_io import append_run, atomic_text, exclusive_run, read_runs, require_diagnosis_commit, successful_attempts

RESULTS = HERE / 'results.json'
RES_DIR = HERE / 'results'
SOLUTION_PATH = 'robot_lab/solution.py'
CODE, DAY = 'CS09', 24
N_TUNE, N_EVAL = 4, 4
MIN_PREDICTION_CHARS = 40
SECTIONS = {'A': 'A', 'B': 'B', 'C': 'C'}
RUNS_COLS = ['time', 'command', 'commit', 'solution_sha', 'outcome']


def now():
    return dt.datetime.now().astimezone().isoformat(timespec='microseconds')


def sha12(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()[:12]


def solution_sha():
    return sha12((HERE / SOLUTION_PATH).read_text(encoding='utf-8'))


def clean(value):
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [clean(v) for v in value]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError('Metric không hữu hạn trong mô phỏng 2D')
    return value


def check_mssv(value):
    if not re.fullmatch(r'[A-Za-z0-9]{4,20}', value):
        raise ValueError('MSSV cần 4–20 ký tự chữ hoặc số')
    return value


def seeds_for(mssv):
    return {'tuning': [student_seed(DAY, f'{mssv}-T{i}', CODE) for i in range(N_TUNE)],
            'eval': [student_seed(DAY, f'{mssv}-E{i}', CODE) for i in range(N_EVAL)]}


def load(mssv):
    if RESULTS.exists():
        res = json.loads(RESULTS.read_text(encoding='utf-8'))
        if res.get('mssv') != mssv or res.get('seeds') != seeds_for(mssv):
            raise ValueError('results.json không đúng MSSV hoặc seed của phiên mô phỏng 2D')
        return res
    return {'lab': 'day24-robot', 'code': CODE, 'mssv': mssv, 'seeds': seeds_for(mssv), 'predictions': {}}


def save(res):
    with atomic_text(RESULTS) as handle:
        json.dump(clean(res), handle, ensure_ascii=False, indent=2)


def git_commit():
    try:
        p = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=HERE,
                           capture_output=True, text=True, timeout=5)
        return p.stdout.strip() if p.returncode == 0 else ''
    except (OSError, subprocess.TimeoutExpired):
        return ''


def log_run(command, outcome, *, commit=None):
    RES_DIR.mkdir(exist_ok=True)
    recorded_commit = git_commit() if commit is None else commit
    append_run(RES_DIR / 'runs.csv', RUNS_COLS, [now(), command, recorded_commit, solution_sha(), outcome])


def diagnosis_commit(res, *, revision=None):
    return require_diagnosis_commit(HERE, SOLUTION_PATH, res, revision=revision)


def stamp(res, section, prediction=None):
    attempt = successful_attempts(RES_DIR / 'runs.csv', section) + 1
    result = {'time': now(), 'solution_sha': solution_sha(), 'attempt': attempt}
    if prediction:
        result['prediction_sha'] = sha12(res['predictions'][prediction]['text'])
    return result


def write_csv(name, rows):
    RES_DIR.mkdir(exist_ok=True)
    cols = sorted({k for r in rows for k in r})
    with atomic_text(RES_DIR / f'{name}.csv') as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for row in clean(rows):
            w.writerow({k: json.dumps(v, ensure_ascii=False, sort_keys=True) if isinstance(v, (dict, list)) else v
                        for k, v in row.items()})


def need_prediction(res, name):
    p = res['predictions'].get(name)
    if not p or len(p.get('text', '')) < MIN_PREDICTION_CHARS or p.get('sha') != sha12(p['text']):
        raise ValueError(f'Cần predict {name} với ít nhất 40 ký tự trước thí nghiệm mô phỏng 2D')
    if not successful_attempts(RES_DIR / 'runs.csv', f'predict {name}',
                               not_before=dt.datetime.fromisoformat(p['time'])):
        raise ValueError(f'Dự đoán {name} chưa ghi đủ vào nhật ký. Chạy lại predict {name} trước thí nghiệm.')


def public_experiment(name, out, revealed=False):
    """Chưa reveal thì không lộ độ đúng hay thời điểm lỗi ẩn qua metric TN C."""
    out = clean(out)
    if name == 'C' and not revealed:
        hidden = {'correct', 'delay', 'false_alarms_per_min', 'loss', 'detected', 'delay_censored'}
        out['rows'] = [{k: v for k, v in row.items() if k not in hidden}
                       if row['split'] == 'eval' else row for row in out['rows']]
    return out


def run_section(res, name):
    from robot_lab.experiments import run_experiment
    need_prediction(res, name)
    out = run_experiment(name, res['seeds'])
    res[name] = {**public_experiment(name, out, 'reveal' in res), **stamp(res, name, name)}
    write_csv(name, res[name]['rows'])
    save(res)
    log_run(name, f"ok; lần {res[name]['attempt']}")
    print(f"Mô phỏng 2D · TN {name}: chọn trên tuning {out['chosen']}; "
          f"{sum(r['split'] == 'eval' for r in out['rows'])} dòng eval")


def run_diagnose(res):
    from robot_lab.experiments import dataset, diagnostic_signals
    from robot_lab.solution import diagnose
    if 'reveal' in res:
        raise ValueError('Đã reveal: không được sửa chẩn đoán mô phỏng 2D')
    if 'C' not in res:
        raise ValueError('Chạy TN C để chốt phương pháp trên tuning trước diagnose')
    chosen = res['C']['chosen']
    diagnoses = []
    for seed in res['seeds']['eval']:
        data, _ = dataset(int(seed))
        diagnoses.append({'seed': seed, **clean(diagnose(diagnostic_signals(data), **chosen))})
    res['diagnose'] = {**stamp(res, 'diagnose', 'C'), 'chosen': chosen, 'rows': diagnoses}
    save(res)
    log_run('diagnose', 'ok')
    print('Mô phỏng 2D · Đã ghi chẩn đoán và thời điểm trước reveal')


def run_reveal(res):
    from robot_lab.experiments import dataset
    if 'diagnose' not in res or dt.datetime.fromisoformat(res['diagnose']['time']) >= dt.datetime.fromisoformat(now()):
        raise ValueError('Phải ghi diagnose với thời điểm cũ hơn reveal')
    if res['diagnose']['solution_sha'] != solution_sha():
        raise ValueError('Lời giải đã đổi sau diagnose; cần chẩn đoán lại trước reveal')
    if res['diagnose'].get('attempt') != successful_attempts(RES_DIR / 'runs.csv', 'diagnose'):
        raise ValueError('Chẩn đoán chưa ghi đủ vào nhật ký. Chạy lại diagnose trước reveal.')
    commit = diagnosis_commit(res)
    rows = [{'seed': s, 'fault': dataset(int(s))[1]['fault']} for s in res['seeds']['eval']]
    if 'C' in res:
        from robot_lab.experiments import run_c
        tuning = [r for r in res['C']['rows'] if r['split'] == 'tuning']
        res['C']['rows'] = tuning + clean(run_c(res['seeds']['eval'], settings=[res['C']['chosen']]))
        write_csv('C', res['C']['rows'])
    res['reveal'] = {**stamp(res, 'reveal'), 'diagnosis_time': res['diagnose']['time'], 'rows': clean(rows)}
    save(res)
    log_run('reveal', 'ok', commit=commit)
    print('Mô phỏng 2D · Ground truth sau chẩn đoán:', clean(rows))


def cmd_check(mssv):
    from robot_lab import solution as S
    from robot_lab.experiments import dataset
    data, _ = dataset(0, 'tuning', 0)
    print(f'Mô phỏng 2D · Python {sys.version.split()[0]}, NumPy {np.__version__}')
    probes = [lambda: S.ekf_predict(np.zeros(3), np.eye(3), .1, .02),
              lambda: S.beacon_update(np.zeros(3), np.eye(3), [1., 0.], [1., 0.], np.eye(2)),
              lambda: S.fuse_gyro(data['odom'][:5], data['gyro']),
              lambda: S.estimate_time_offset(data), lambda: S.gate_and_associate(np.eye(2)),
              lambda: S.predict_ctrv(np.array([0., 0., 1., 0.]), [1., 2., 3.]),
              lambda: S.innovation_whiteness(np.random.default_rng(0).normal(size=500), 20)]
    failed = False
    for n, fn in enumerate(probes, 1):
        try:
            fn(); print(f'[PASS] TODO {n}')
        except NotImplementedError:
            print(f'[FAIL] TODO {n} chưa làm'); failed = True
        except Exception as e:
            print(f'[FAIL] TODO {n}: {e}'); failed = True
    print('Tuning: sạch, wheel_slip, gyro_drift, lidar_jump; onset=25 s (mô phỏng 2D)')
    print('Seed:', seeds_for(mssv))
    if failed:
        raise ValueError('Có TODO chưa chạy được')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    for name in ('check', 'predict', 'A', 'B', 'C', 'diagnose', 'reveal', 'all'):
        q = sub.add_parser(name)
        q.add_argument('--mssv', required=True)
        if name == 'predict':
            q.add_argument('experiment', choices=list(SECTIONS)); q.add_argument('text', nargs='+')
    args = p.parse_args(argv)
    try:
        with exclusive_run(RES_DIR.parent):
            return run_command(args)
    except (ValueError, OSError) as exc:
        print(f'[FAIL] {exc}', file=sys.stderr)
        return 1


def run_command(args):
    command = args.command
    label = f'predict {args.experiment}' if command == 'predict' else command
    try:
        check_mssv(args.mssv)
        res = load(args.mssv)
        if command == 'check':
            cmd_check(args.mssv)
        elif command == 'predict':
            name, text = args.experiment, ' '.join(args.text).strip()
            if name in res:
                raise ValueError('Không sửa dự đoán sau khi đã thấy kết quả')
            if len(text) < MIN_PREDICTION_CHARS:
                raise ValueError('Dự đoán cần ít nhất 40 ký tự')
            res['predictions'][name] = {'text': text, 'sha': sha12(text), 'time': now()}
            save(res)
        elif command in SECTIONS:
            run_section(res, command); return 0
        elif command == 'diagnose':
            run_diagnose(res); return 0
        elif command == 'reveal':
            run_reveal(res); return 0
        else:
            for name in SECTIONS:
                need_prediction(res, name)
            for name in SECTIONS:
                run_section(res, name)
            if 'reveal' not in res:
                run_diagnose(res)
            log_run('all', 'ok'); return 0
        log_run(label, 'ok')
        return 0
    except (ValueError, OSError, KeyError, NotImplementedError) as exc:
        try:
            log_run(label, f'lỗi: {exc}')
        except (OSError, ValueError) as log_error:
            print(f'[FAIL] Không thể ghi nhật ký: {log_error}', file=sys.stderr)
        print(f'[FAIL] {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
