# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""`jh update`: get the latest version with git and reinstall dependencies. Personal data is git-ignored,
so it is never touched."""
from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass

from jobhunter.core import storage

REPO_URL = "https://github.com/Technophyle-0926/job-hunter"


class UpdateError(Exception):
    pass


@dataclass
class UpdateResult:
    before: str
    after: str
    changed: bool
    log: list[str]


def _git(*args: str, check: bool = True) -> str:
    r = subprocess.run(["git", *args], cwd=storage.APP, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise UpdateError((r.stderr or r.stdout).strip() or f"git {' '.join(args)} failed")
    return r.stdout.strip()


def is_git_install() -> bool:
    try:
        return _git("rev-parse", "--is-inside-work-tree", check=False) == "true"
    except FileNotFoundError:
        return False


def check() -> tuple[str, str, list[str]]:
    """(current commit, latest commit, new commit subjects). Fetches but changes nothing."""
    if not is_git_install():
        raise UpdateError(f"This copy wasn't installed with git. Re-run the installer from {REPO_URL}.")
    branch = _git("rev-parse", "--abbrev-ref", "HEAD")
    _git("fetch", "--quiet", "origin")
    head, remote = _git("rev-parse", "--short", "HEAD"), _git("rev-parse", "--short", f"origin/{branch}")
    log = _git("log", "--format=%s", f"HEAD..origin/{branch}").splitlines()
    return head, remote, log


def update() -> UpdateResult:
    if _git("status", "--porcelain", "--untracked-files=no"):
        raise UpdateError("You have changed files in the tool folder. Undo them (or commit them) and try again: "
                          "`git status` shows which.")
    before, after, log = check()
    if not log:
        return UpdateResult(before, after, False, [])
    _git("pull", "--ff-only", "--quiet")
    r = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "-c", "constraints.txt", "-e", "."],
                       cwd=storage.APP, capture_output=True, text=True)
    if r.returncode != 0:
        raise UpdateError("Updated the code, but installing dependencies failed:\n" + r.stderr[-800:])
    return UpdateResult(before, _git("rev-parse", "--short", "HEAD"), True, log)
