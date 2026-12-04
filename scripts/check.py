# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Run every check before pushing:  python scripts/check.py  [--fast] [--install-hook]

  1. personal-data guard (scripts/guard.py)
  2. copyright headers (scripts/headers.py)
  3. pyflakes
  4. pytest (--fast skips the slow PDF tests)

--install-hook  installs the pre-commit hook (guard + headers on every commit).
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def install_hook() -> None:
    hooks = Path(subprocess.run(["git", "rev-parse", "--git-path", "hooks"], cwd=ROOT, capture_output=True,
                                text=True, check=True).stdout.strip())
    hooks = hooks if hooks.is_absolute() else ROOT / hooks
    hooks.mkdir(parents=True, exist_ok=True)
    dst = hooks / "pre-commit"
    shutil.copyfile(ROOT / "scripts" / "hooks" / "pre-commit", dst)
    dst.chmod(0o755)
    print(f"Installed {dst}")


def main() -> int:
    if "--install-hook" in sys.argv:
        install_hook()
        return 0
    py = sys.executable
    steps = [("Personal-data guard", [py, "scripts/guard.py"]),
             ("Copyright headers", [py, "scripts/headers.py"]),
             ("pyflakes", [py, "-m", "pyflakes", "jobhunter", "tests", "scripts", "hunt.py"]),
             ("pytest", [py, "-m", "pytest", "-q"] + ([] if "--fast" in sys.argv else ["-m", "slow or not slow"]))]
    failed = []
    for name, cmd in steps:
        print(f"── {name}")
        if subprocess.run(cmd, cwd=ROOT).returncode != 0:
            failed.append(name)
    print("\n" + ("All checks passed." if not failed else "FAILED: " + ", ".join(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
