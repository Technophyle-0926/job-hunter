# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Personal-data guard: refuses to let private data into git.

  python scripts/guard.py            check every tracked file (used by the tests)
  python scripts/guard.py --staged   check what is about to be committed (used by the pre-commit hook)

Add extra private words (one per line, e.g. your company or family names) to `.private-words`
in the repo root. That file is git-ignored, so the words themselves are never committed.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FORBIDDEN_PATHS = re.compile(
    r"^(profiles|share|backups|logs)/|(^|/)\.env$|\.db$|(^|/)browser-profile/|\.jhbackup$|\.jhshare$"
    r"|^HANDOFF\.md$|^\.jh-state\.json$|^\.jh-location$|^\.private-words$")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+\.)+[A-Za-z]{2,}")
ALLOWED_EMAIL = re.compile(r"@(example\.(com|org|net)|users\.noreply\.github\.com)$", re.I)
PHONE = re.compile(r"(?:\+91[\s-]?)?(?<![\d.])[6-9]\d{4}[\s-]?\d{5}(?![\d.])")
SECRETS = [re.compile(p) for p in (r"AIza[0-9A-Za-z_\-]{35}", r"\bsk-[A-Za-z0-9_\-]{20,}", r"\bghp_[A-Za-z0-9]{30,}",
                                   r"github_pat_[A-Za-z0-9_]{30,}", r"-----BEGIN [A-Z ]*PRIVATE KEY-----")]
SALARY = re.compile(r"^\s*(current_ctc_lpa|expected_ctc_lpa)\s*:\s*\d", re.M)
FAKE_DATA = "tests/fixtures/"   # fake people: salary values allowed there


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def _private_words() -> list[str]:
    f = ROOT / ".private-words"
    if not f.exists():
        return []
    return [w.strip().lower() for w in f.read_text(encoding="utf-8").splitlines() if w.strip() and not w.startswith("#")]


def check_text(path: str, text: str, words: list[str]) -> list[str]:
    found = []
    for m in EMAIL.finditer(text):
        if not ALLOWED_EMAIL.search(m.group(0)):
            found.append(f"{path}: email address {m.group(0)!r} (use an @example.com address)")
    for m in PHONE.finditer(text):
        if set(re.sub(r"\D", "", m.group(0))[-9:]) != {"0"}:
            found.append(f"{path}: phone number {m.group(0)!r} (use +91 90000 00000)")
    for rx in SECRETS:
        if rx.search(text):
            found.append(f"{path}: looks like an API key or private key")
    if not path.startswith(FAKE_DATA) and SALARY.search(text):
        found.append(f"{path}: salary value")
    low = text.lower()
    for w in words:
        if w in low:
            found.append(f"{path}: private word {w!r} (from .private-words)")
    return found


def scan(staged: bool = False) -> list[str]:
    names = _git("diff", "--cached", "--name-only", "--diff-filter=ACMR").splitlines() if staged \
        else _git("ls-files").splitlines()
    words, problems = _private_words(), []
    for n in names:
        if FORBIDDEN_PATHS.search(n):
            problems.append(f"{n}: personal-data file must never be committed")
            continue
        try:
            data = subprocess.run(["git", "show", f":{n}"], cwd=ROOT, capture_output=True, check=True).stdout \
                if staged else (ROOT / n).read_bytes()
        except (OSError, subprocess.CalledProcessError):
            continue
        if b"\0" in data[:4096]:
            continue  # binary
        if n == "scripts/guard.py":
            continue  # holds the patterns themselves
        problems += check_text(n, data.decode("utf-8", "replace"), words)
    return problems


def main() -> int:
    problems = scan(staged="--staged" in sys.argv)
    if problems:
        print("Personal-data guard: commit refused.\n  " + "\n  ".join(problems))
        print("Fix these, or unstage the files (git restore --staged FILE).")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
