# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Copyright headers on every source file.

  python scripts/headers.py            check tracked files
  python scripts/headers.py --staged   check files about to be committed (pre-commit hook)
  python scripts/headers.py --fix      add the header where it is missing
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINES = ("Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.",
         "Source-available for personal use only; see LICENSE. Do not remove this notice.")
COMMENT = {".py": "#", ".sh": "#", ".ps1": "#", "": "#"}
EXTRA = {"scripts/hooks/pre-commit"}   # source files without an extension


def wanted(name: str) -> bool:
    return name in EXTRA or Path(name).suffix in (".py", ".sh", ".ps1")


def header(name: str) -> str:
    c = COMMENT[Path(name).suffix]
    return "".join(f"{c} {line}\n" for line in LINES)


def has_header(text: str) -> bool:
    return all(line in "\n".join(text.splitlines()[:5]) for line in LINES)


def add_header(name: str, text: str) -> str:
    if has_header(text):
        return text
    if text.startswith("#!"):
        first, _, rest = text.partition("\n")
        return f"{first}\n{header(name)}{rest}"
    return header(name) + text


def _names(staged: bool) -> list[str]:
    args = ["diff", "--cached", "--name-only", "--diff-filter=ACMR"] if staged else ["ls-files"]
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [n for n in out.splitlines() if wanted(n)]


def main() -> int:
    staged, fix = "--staged" in sys.argv, "--fix" in sys.argv
    missing = []
    for n in _names(staged):
        p = ROOT / n
        text = subprocess.run(["git", "show", f":{n}"], cwd=ROOT, capture_output=True, text=True).stdout \
            if staged else p.read_text(encoding="utf-8")
        if has_header(text):
            continue
        if fix:
            p.write_text(add_header(n, p.read_text(encoding="utf-8")), encoding="utf-8")
            print(f"added: {n}")
        else:
            missing.append(n)
    if missing:
        print("Copyright header missing (run `python scripts/headers.py --fix`):\n  " + "\n  ".join(missing))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
