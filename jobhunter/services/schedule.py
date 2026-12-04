# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Optional automatic searches: cron on macOS/Linux, Task Scheduler on Windows.

Only searches are scheduled (fetching jobs and gigs). Applying always stays manual.
Entries are tagged with MARK / the JobHunter- task prefix so they can be found and removed exactly.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys

from jobhunter.core import storage

MARK = "# job-hunter-v2"
TASK_PREFIX = "JobHunter-"
TASKS = [  # (name, when (for people), cron spec, schtasks args, jh args)
    ("daily-jobs", "Every day 09:30", "30 9 * * *", ["/SC", "DAILY", "/ST", "09:30"], ["jobs", "fetch", "--quiet"]),
    ("gigs-fri", "Friday 19:00", "0 19 * * 5", ["/SC", "WEEKLY", "/D", "FRI", "/ST", "19:00"], ["gigs", "fetch", "--quiet"]),
    ("gigs-sat", "Saturday 08:00", "0 8 * * 6", ["/SC", "WEEKLY", "/D", "SAT", "/ST", "08:00"], ["gigs", "fetch", "--quiet"]),
]


class ScheduleError(Exception):
    pass


def log_file() -> str:
    storage.logs_dir().mkdir(parents=True, exist_ok=True)
    return str(storage.logs_dir() / "scheduled.log")


def _cmd(args: list[str]) -> list[str]:
    return [sys.executable, "-m", "jobhunter"] + args


def _cron_lines() -> list[str]:
    q = lambda s: "'" + s.replace("'", "'\\''") + "'"  # noqa: E731
    return [f"{spec} cd {q(str(storage.APP))} && {' '.join(q(x) for x in _cmd(a))} >> {q(log_file())} 2>&1 {MARK}:{name}"
            for name, _, spec, _, a in TASKS]


def _current_cron() -> list[str]:
    if not shutil.which("crontab"):
        return []
    r = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    return r.stdout.splitlines() if r.returncode == 0 else []


def _write_cron(lines: list[str]) -> None:
    r = subprocess.run(["crontab", "-"], input="\n".join(lines) + ("\n" if lines else ""), text=True, capture_output=True)
    if r.returncode:
        raise ScheduleError(r.stderr.strip() or "crontab failed")


def status() -> list[str]:
    """The installed entries (empty list = off)."""
    if os.name == "nt":
        out = []
        for name, *_ in TASKS:
            r = subprocess.run(["schtasks", "/Query", "/TN", f"{TASK_PREFIX}{name}"], capture_output=True, text=True)
            if r.returncode == 0:
                out.append(f"{TASK_PREFIX}{name}")
        return out
    return [line for line in _current_cron() if MARK in line]


def install() -> None:
    if os.name == "nt":
        for name, _, _, sched, a in TASKS:
            cmdline = subprocess.list2cmdline(["cmd", "/c", f'cd /d "{storage.APP}" && '
                                               + subprocess.list2cmdline(_cmd(a)) + f' >> "{log_file()}" 2>&1'])
            r = subprocess.run(["schtasks", "/Create", "/F", "/TN", f"{TASK_PREFIX}{name}", "/TR", cmdline] + sched,
                               capture_output=True, text=True)
            if r.returncode:
                raise ScheduleError(r.stderr.strip() or r.stdout.strip())
        return
    if not shutil.which("crontab"):
        raise ScheduleError("crontab isn't available on this system.")
    _write_cron([line for line in _current_cron() if MARK not in line] + _cron_lines())


def remove() -> int:
    """Removes only Job Hunter's entries. Returns how many were removed."""
    found = status()
    if not found:
        return 0
    if os.name == "nt":
        for task in found:
            subprocess.run(["schtasks", "/Delete", "/F", "/TN", task], capture_output=True)
        return len(found)
    _write_cron([line for line in _current_cron() if MARK not in line])
    return len(found)
