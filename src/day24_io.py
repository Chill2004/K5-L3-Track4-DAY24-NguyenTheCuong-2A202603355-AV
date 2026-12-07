"""I/O shared by the AV and Robot lab commands."""
from contextlib import contextmanager
import csv
from datetime import datetime
from errno import EACCES, EAGAIN, EDEADLK, EWOULDBLOCK
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile


@contextmanager
def exclusive_run(directory):
    """Hold a native lock until the command exits, including after interruption."""
    with (directory / ".day24.lock").open("a+b") as handle:
        try:
            if os.name == "nt":
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            if error.errno not in {EACCES, EAGAIN, EDEADLK, EWOULDBLOCK}:
                raise
            raise ValueError("Thư mục nhánh đang được dùng. Chờ lệnh kia kết thúc rồi chạy lại.") from error
        yield


@contextmanager
def atomic_text(path):
    """Replace a result file only after its complete contents were written."""
    temporary = NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="", dir=path.parent,
        prefix=".day24-", suffix=".tmp", delete=False,
    )
    staged = Path(temporary.name)
    try:
        with temporary:
            yield temporary
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)


def read_runs(path):
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
    if any(None in row or None in row.values() for row in rows):
        raise ValueError("Nhật ký runs.csv có dòng bị cắt hoặc sai số cột.")
    return reader.fieldnames, rows


def append_run(path, header, row):
    previous = []
    if path.exists() and path.stat().st_size:
        columns, previous = read_runs(path)
        if columns != header:
            raise ValueError("Nhật ký runs.csv sai tiêu đề.")
    with atomic_text(path) as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows([item[column] for column in header] for item in previous)
        writer.writerow(row)


def successful_attempts(path, command, *, not_before=None):
    if not path.exists() or not path.stat().st_size:
        return 0
    columns, rows = read_runs(path)
    if not columns or not {"command", "outcome"}.issubset(columns):
        raise ValueError("Nhật ký runs.csv thiếu cột command hoặc outcome.")
    if not_before is not None and "time" not in columns:
        raise ValueError("Nhật ký runs.csv thiếu cột time.")
    return sum(
        row["command"] == command and row["outcome"].startswith("ok")
        and (not_before is None or datetime.fromisoformat(row["time"]) >= not_before)
        for row in rows
    )


def require_diagnosis_commit(directory, solution_path, res, *, revision=None):
    """Return the commit containing the current diagnosis and solution before reveal."""
    if revision is not None and not re.fullmatch(r"[0-9a-f]{4,64}", revision):
        raise ValueError("Dòng reveal thành công trong runs.csv thiếu mã commit chẩn đoán hợp lệ.")

    ref = "HEAD" if revision is None else revision
    action = (
        "Commit lời giải và results.json có chẩn đoán hiện tại trước khi chạy reveal."
        if revision is None else "Giữ commit trước reveal trong lịch sử nhánh nộp."
    )

    def git(*args):
        return subprocess.run(
            ["git", *args], cwd=directory, capture_output=True, encoding="utf-8",
            check=True, timeout=5,
        ).stdout

    try:
        commit = git("rev-parse", "--verify", f"{ref}^{{commit}}").strip()
        prefix = "./"
        if revision is not None:
            git("merge-base", "--is-ancestor", commit, "HEAD")
            if not git("ls-tree", "--name-only", commit, "--", "results.json"):
                # Before the skeleton migration, av/ and robot/ lived at the repo root.
                prefix = f"{directory.name}/"
        saved = json.loads(git("show", f"{commit}:{prefix}results.json"))
        saved_solution = git("show", f"{commit}:{prefix}{solution_path}")
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        raise ValueError(f"Thiếu commit chẩn đoán hợp lệ tại {ref}. {action}") from error

    fields = ("lab", "code", "mssv", "seeds", "diagnose")
    if (not isinstance(saved, dict) or "reveal" in saved
            or any(saved.get(key) != res[key] for key in fields)
            or saved_solution != (directory / solution_path).read_text(encoding="utf-8")):
        raise ValueError(f"Commit chẩn đoán {ref} phải chứa đúng lời giải và chẩn đoán trước reveal. {action}")
    return commit
