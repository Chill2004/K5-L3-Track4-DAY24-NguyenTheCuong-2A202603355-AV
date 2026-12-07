"""Chạy thí nghiệm nhánh AV (mô phỏng 2D FusionNight); ghi dự đoán trước khi thấy kết quả A/B/C.

Thứ tự: check → predict A/B/C → A → B → C → diagnose → reveal. B và C dùng lag đã chốt ở A.
"""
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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from day24_io import append_run, atomic_text, exclusive_run, read_runs, require_diagnosis_commit, successful_attempts

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from avsim.seeds import student_seed  # noqa: E402

RESULTS = HERE / 'results.json'
RES_DIR = HERE / 'results'
SOLUTION_PATH = 'av_lab/solution.py'
CODE, DAY = 'CS09', 24
N_TUNE, N_EVAL = 4, 4
MIN_PREDICTION_CHARS = 40
SECTIONS = {'A': 'A', 'B': 'B', 'C': 'C'}
RUNS_COLS = ['time', 'command', 'commit', 'solution_sha', 'outcome']
# Metric sau sửa của eval TN C: chưa reveal thì ẩn, vì độ cải thiện để lộ chẩn đoán đúng hay sai.
POST_FIX = ('rmse_pos', 'rmse_vel', 'mota', 'id_switches', 'nis_mean', 'nis_in_band', 'nees_in_band',
            'HOTA', 'DetA', 'AssA', 'IDF1')
HIDDEN_C = {'correct', 'onset_error', *POST_FIX}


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
    return {'lab': 'day24-av', 'code': CODE, 'mssv': mssv, 'seeds': seeds_for(mssv), 'predictions': {}}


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


def chosen_lag(res):
    from av_lab.experiments import lag_from
    if 'A' not in res:
        raise ValueError('Chạy TN A trước: B và C dùng lag đã chốt ở A')
    return lag_from(res['A']['chosen'])


def public_experiment(name, out, revealed=False):
    """Chưa reveal thì không lộ độ đúng của chẩn đoán qua metric eval TN C."""
    out = clean(out)
    if name == 'C' and not revealed:
        out['rows'] = [{k: v for k, v in row.items() if k not in HIDDEN_C}
                       if row['split'] == 'eval' else row for row in out['rows']]
    return out


def run_section(res, name):
    from av_lab.experiments import run_experiment
    need_prediction(res, name)
    lag = chosen_lag(res) if name != 'A' else 0.15
    out = run_experiment(name, res['seeds'], lag=lag)
    res[name] = {**public_experiment(name, out, 'reveal' in res), **stamp(res, name, name)}
    write_csv(name, res[name]['rows'])
    save(res)
    log_run(name, f"ok; lần {res[name]['attempt']}")
    print(f"Mô phỏng 2D · TN {name}: chọn trên tuning {out['chosen']}; "
          f"{sum(r['split'] == 'eval' for r in out['rows'])} dòng eval")


def diagnoses_for(seeds, lag):
    from av_lab.experiments import diagnose_seed, public_diagnosis
    return [{'seed': s, **clean(public_diagnosis(diagnose_seed(int(s), 'eval', i, 0, lag)))}
            for i, s in enumerate(seeds)]


def run_diagnose(res):
    if 'reveal' in res:
        raise ValueError('Đã reveal: không được sửa chẩn đoán mô phỏng 2D')
    if 'C' not in res:
        raise ValueError('Chạy TN C để chốt phương pháp trên tuning trước diagnose')
    lag = chosen_lag(res)
    res['diagnose'] = {**stamp(res, 'diagnose', 'C'), 'lag': lag, 'rows': diagnoses_for(res['seeds']['eval'], lag)}
    save(res)
    log_run('diagnose', 'ok')
    print('Mô phỏng 2D · Đã ghi chẩn đoán (cảm biến, loại lỗi, onset) trước reveal')


def reveal_rows(seeds):
    from av_lab.experiments import dataset
    return clean([{'seed': s, 'fault': dataset(int(s), 'eval', i)[1]['fault']} for i, s in enumerate(seeds)])


def run_reveal(res):
    from av_lab.experiments import run_c
    if 'diagnose' not in res or dt.datetime.fromisoformat(res['diagnose']['time']) >= dt.datetime.fromisoformat(now()):
        raise ValueError('Phải ghi diagnose với thời điểm cũ hơn reveal')
    if res['diagnose']['solution_sha'] != solution_sha():
        raise ValueError('Lời giải đã đổi sau diagnose; cần chẩn đoán lại trước reveal')
    if res['diagnose'].get('attempt') != successful_attempts(RES_DIR / 'runs.csv', 'diagnose'):
        raise ValueError('Chẩn đoán chưa ghi đủ vào nhật ký. Chạy lại diagnose trước reveal.')
    commit = diagnosis_commit(res)
    rows = reveal_rows(res['seeds']['eval'])
    tuning = [r for r in res['C']['rows'] if r['split'] == 'tuning']
    res['C']['rows'] = tuning + clean(run_c(res['seeds']['eval'], settings=[res['C']['chosen']],
                                            lag=res['diagnose']['lag']))
    write_csv('C', res['C']['rows'])
    res['reveal'] = {**stamp(res, 'reveal'), 'diagnosis_time': res['diagnose']['time'], 'rows': rows}
    save(res)
    log_run('reveal', 'ok', commit=commit)
    print('Mô phỏng 2D · Ground truth sau chẩn đoán:', rows)


def cmd_check(mssv):
    from av_lab import solution as S
    from avsim.road import Road
    road = Road([0.0, 400.0], [0.0, 0.0], lanes=3)
    rng = np.random.default_rng(0)
    x4, ego = np.array([20.0, 1.0, 8.0, 0.5]), (0.0, 0.0, 0.0, 10.0, 0.0)
    meas = {'t': np.arange(50) * 0.1, 'sensor': np.zeros(50, int)}
    print(f'Mô phỏng 2D · Python {sys.version.split()[0]}, NumPy {np.__version__}')
    probes = [lambda: (S.cv_transition(.1), S.process_noise(.1, 1.0)),
              lambda: S.joseph_update(x4, np.eye(4), S.h_polar(x4, ego), S.h_polar(x4, ego),
                                      S.H_polar(x4, ego), np.eye(3) * .1),
              lambda: (S.nis_consistency(rng.chisquare(2, 200), 2), S.innovation_whiteness(rng.normal(size=300))),
              lambda: S.gate_and_associate(np.eye(2), 9.21),
              lambda: S.estimate_time_offset(lambda tau: np.full(20, 1.0 + abs(tau - 0.2))),
              lambda: (S.predict_cv(x4), S.predict_ctrv(x4, 0.1)),
              lambda: S.brier_min_fde(*S.predict_multimodal(x4, road), S.predict_cv(x4)),
              lambda: S.diagnose(meas, {})]
    failed = False
    for n, fn in enumerate(probes, 1):
        try:
            fn(); print(f'[PASS] TODO {n}')
        except NotImplementedError:
            print(f'[FAIL] TODO {n} chưa làm'); failed = True
        except Exception as e:
            print(f'[FAIL] TODO {n}: {e}'); failed = True
    print('Tuning A/B: không lỗi; tuning C: radar bias, camera latency, lidar dropout, camera bias; '
          'onset = 10 s (mô phỏng 2D)')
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
