# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Reset (delete all data, keep the tool) and panic delete (delete data + the tool).

`plan()` lists the steps; `execute()` runs them and reports what worked. Confirmation is the
interface's job (interface/menus/privacy.py) and is mandatory there.

Safety rules built in:
  * Only known Job Hunter items are deleted (storage.DATA_ITEMS, the temp folder, its own schedule
    entries and shortcut). The data folder itself is removed only if it carries the portable marker.
  * The tool folder is deleted only if it really is this tool (looks_like_tool).
  * Processes are never killed; a browser still using saved logins stops the run before anything is deleted.
"""
from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from jobhunter.core import files, storage, system
from jobhunter.services import portable, privacy, schedule, shortcut

DATA, ALL = "data", "all"
MODES = {DATA: "Reset the tool: delete all data, keep the tool installed",
         ALL: "Delete data + the tool: remove everything Job Hunter put on this computer"}


ITEM_LABELS = {"profiles": "all profiles (resumes, settings, jobs, saved logins, applications)",
               ".jh-state.json": "the active-profile setting", "logs": "logs", ".env": "API keys (.env)",
               "backups": "profile backups", "share": "share packs you made"}


class Blocked(Exception):
    pass


@dataclass
class Step:
    label: str
    action: Callable[[], str | None]
    size: int = 0


@dataclass
class Report:
    done: list[str] = field(default_factory=list)
    failed: list[tuple[str, str]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def looks_like_tool(folder: Path) -> bool:
    folder = Path(folder).resolve()
    if folder in (Path.home().resolve(), Path(folder.anchor)) or len(folder.parts) < 3:
        return False
    py = folder / "pyproject.toml"
    return (folder / "jobhunter" / "core" / "storage.py").exists() and py.exists() \
        and 'name = "jobhunter"' in py.read_text(encoding="utf-8", errors="ignore")


def preflight(mode: str) -> list[str]:
    """Problems that must be fixed first (nothing is deleted while any remain)."""
    problems = []
    busy = privacy.browsers_in_use()
    if busy:
        problems.append(f"A browser window Job Hunter opened is still using saved logins (profile {', '.join(busy)}). "
                        "Close that window first.")
    if mode == ALL:
        if not looks_like_tool(storage.APP):
            problems.append(f"{storage.APP} doesn't look like the Job Hunter folder, so it won't be deleted.")
        if system.IS_WINDOWS and files.is_inside(Path.cwd(), storage.APP):
            problems.append("Your terminal is inside the tool folder, and Windows can't delete a folder that's open. "
                            f"Run `cd {storage.APP.parent}` and start again.")
    return problems


def _remove(path: Path) -> Callable[[], str | None]:
    def run():
        files.remove(path)
    return run


def plan(mode: str, include_playwright: bool = False) -> list[Step]:
    steps: list[Step] = [
        Step("Turn off scheduled searches", lambda: f"removed {schedule.remove()} entries"),
        Step("Clear the clipboard if it still holds text Job Hunter copied",
             lambda: "cleared" if system.clear_clipboard_if_ours() else "nothing of ours on it"),
    ]
    _, is_portable, connected = portable.status()
    if is_portable and not connected:
        def missing():
            raise RuntimeError(f"The data drive ({storage.pointer_target()}) isn't connected, so the data on it "
                               "was NOT deleted. Connect it and run this again.")
        steps.append(Step("Delete data on the data drive", missing))
    else:
        root = storage.data_root()
        for name in storage.DATA_ITEMS:
            p = root / name
            if p.exists() or p.is_symlink():
                steps.append(Step(f"Delete {ITEM_LABELS.get(name, name)}", _remove(p), files.size_of(p)))
        if is_portable:
            def tidy_drive():
                (root / portable.MARKER).unlink(missing_ok=True)
                try:
                    root.rmdir()
                    return f"removed {root}"
                except OSError:
                    return f"left {root} (it has other files)"
            steps.append(Step("Remove the data folder on the drive", tidy_drive))
            steps.append(Step("Forget the data-drive location", _remove(storage.POINTER)))
    steps.append(Step("Delete temporary files", _remove(storage.temp_dir()), files.size_of(storage.temp_dir())))
    if mode == ALL:
        steps.append(Step("Remove the `jh` shortcut", lambda: "removed" if shortcut.remove() else "none installed"))
        if include_playwright:
            pw = system.playwright_cache()
            steps.append(Step("Delete Playwright's browser download", _remove(pw), files.size_of(pw)))
        steps.append(Step("Delete the tool folder (code, .venv, git history)", _delete_tool,
                          files.size_of(storage.APP)))
    return steps


def _delete_tool() -> str:
    app = storage.APP
    if not looks_like_tool(app):
        raise RuntimeError(f"{app} doesn't look like the Job Hunter folder; not deleted.")
    if system.IS_WINDOWS:
        return _windows_delete_later(app)
    os.chdir(Path.home())  # don't sit inside the folder being deleted
    files.remove(app)
    return f"deleted {app}"


def _windows_delete_later(app: Path) -> str:
    """Windows can't delete files of a running program, so a helper waits for jh to exit, then deletes."""
    import tempfile

    pids = [os.getpid(), os.getppid()]
    waits = "\n".join(f'tasklist /FI "PID eq {p}" 2>NUL | find "{p}" >NUL && (timeout /t 1 /nobreak >NUL & goto wait)'
                      for p in pids)
    script = Path(tempfile.gettempdir()) / f"jobhunter-remove-{os.getpid()}.cmd"
    script.write_text(f"@echo off\r\n:wait\r\n{waits}\r\nrmdir /s /q \"{app}\"\r\n(goto) 2>nul & del \"%~f0\"\r\n",
                      encoding="utf-8")
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen(["cmd", "/c", str(script)], creationflags=flags, close_fds=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.chdir(Path.home())
    return "the folder will be deleted a few seconds after Job Hunter closes"


def execute(steps: list[Step], on_step: Callable[[Step, str | None, Exception | None], None] | None = None) -> Report:
    rep = Report()
    for st in steps:
        try:
            msg = st.action()
            rep.done.append(f"{st.label}" + (f" ({msg})" if msg else ""))
            if on_step:
                on_step(st, msg, None)
        except Exception as e:  # keep going: delete as much as possible, then report
            rep.failed.append((st.label, f"{type(e).__name__}: {e}"))
            if on_step:
                on_step(st, None, e)
    if sys.platform != "win32":
        rep.notes.append("If your terminal was inside the deleted folder, run `cd ~`.")
    return rep
