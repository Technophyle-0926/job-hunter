# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""The optional `jh` shortcut that setup.sh / setup.ps1 can add so the command works from any folder.

macOS/Linux: a symlink ~/.local/bin/jh -> <tool>/.venv/bin/jh
Windows:     <tool>\\.venv\\Scripts added to the user's PATH
Only entries that point into this tool folder are ever reported or removed.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from jobhunter.core import files, storage, system

LINK = Path.home() / ".local" / "bin" / "jh"


def scripts_dir() -> Path:
    return storage.APP / ".venv" / ("Scripts" if system.IS_WINDOWS else "bin")


def _user_path() -> str:
    r = subprocess.run(["powershell", "-NoProfile", "-Command", "[Environment]::GetEnvironmentVariable('Path','User')"],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def find() -> str | None:
    """Description of the installed shortcut, or None."""
    if system.IS_WINDOWS:
        entries = [e for e in _user_path().split(";") if e]
        mine = [e for e in entries if Path(e).resolve() == scripts_dir().resolve()]
        return f"PATH entry {mine[0]}" if mine else None
    if LINK.is_symlink() and files.is_inside(Path(LINK.resolve()), storage.APP):
        return str(LINK)
    return None


def remove() -> bool:
    if not find():
        return False
    if system.IS_WINDOWS:
        keep = [e for e in _user_path().split(";") if e and Path(e).resolve() != scripts_dir().resolve()]
        value = ";".join(keep).replace("'", "''")
        r = subprocess.run(["powershell", "-NoProfile", "-Command",
                            f"[Environment]::SetEnvironmentVariable('Path', '{value}', 'User')"], capture_output=True)
        return r.returncode == 0
    LINK.unlink(missing_ok=True)
    return True
