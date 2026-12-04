# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""What Job Hunter stores on this computer, plus the gentle clean-ups (log out, clear history).

`inventory()` is the single list of everything the tool keeps; reset and panic delete use it,
so what you see is exactly what gets removed.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from jobhunter.core import files, storage, system
from jobhunter.services import backup, schedule, shortcut

# kinds, in the order they're shown
PERSONAL, LOGINS, KEYS, HISTORY, SYSTEM, TOOL, SHARED = ("personal", "logins", "keys", "history", "system", "tool",
                                                          "shared")


@dataclass
class Item:
    label: str
    kind: str
    paths: list[Path] = field(default_factory=list)
    detail: str = ""
    profile: str = ""

    @property
    def size(self) -> int:
        return sum(files.size_of(p) for p in self.paths)

    @property
    def present(self) -> bool:
        return bool(self.detail) or any(p.exists() or p.is_symlink() for p in self.paths)


def _profile_items(name: str) -> list[Item]:
    p = storage.Profile(name)
    out = [Item(f"{name}: resume, settings, notes", PERSONAL, [p.resume, p.settings, p.notes], profile=name),
           Item(f"{name}: jobs & gigs database", HISTORY, [p.db], profile=name),
           Item(f"{name}: applications, reports, built resumes", HISTORY, [p.out], profile=name),
           Item(f"{name}: saved website logins", LOGINS, [p.browser], profile=name)]
    known = {x for i in out for x in i.paths}
    extra = [f for f in p.dir.iterdir() if f not in known] if p.dir.exists() else []
    if extra:
        out.append(Item(f"{name}: other files", PERSONAL, extra, profile=name))
    return out


def inventory(include_tool: bool = True) -> list[Item]:
    items: list[Item] = []
    for name in storage.list_profiles():
        items += _profile_items(name)
    # folders that look like profiles but are incomplete still hold data
    pdir = storage.profiles_dir()
    if pdir.exists():
        for d in pdir.iterdir():
            if d.is_dir() and d.name not in storage.list_profiles():
                items.append(Item(f"profiles/{d.name} (incomplete)", PERSONAL, [d]))
    items += [
        Item("API keys (.env)", KEYS, [storage.env_file()]),
        Item("Backups of profiles", PERSONAL, [storage.backups_dir()]),
        Item("Share packs you made", PERSONAL, [storage.share_dir()]),
        Item("Logs", HISTORY, [storage.logs_dir()]),
        Item("Active-profile setting", SYSTEM, [storage.state_file()]),
        Item("Temporary files (previews)", SYSTEM, [storage.temp_dir()]),
    ]
    sched = schedule.status()
    items.append(Item("Scheduled searches", SYSTEM, detail=f"{len(sched)} entr{'y' if len(sched) == 1 else 'ies'}"
                      if sched else ""))
    sc = shortcut.find()
    items.append(Item("`jh` shortcut", SYSTEM, detail=sc or ""))
    if storage.is_portable():
        items.append(Item("Pointer to the data drive (.jh-location)", SYSTEM, [storage.POINTER]))
    if include_tool:
        items.append(Item("The tool itself (code, .venv, git history)", TOOL, [storage.APP]))
        items.append(Item("Playwright browser download (shared with other projects)", SHARED,
                          [system.playwright_cache()]))
    return [i for i in items if i.present]


def personal_size() -> int:
    return sum(i.size for i in inventory(include_tool=False) if i.kind != SYSTEM or i.paths)


def browsers_in_use() -> list[str]:
    return [n for n in storage.list_profiles() if system.browser_in_use(storage.Profile(n).browser)]


def sync_warnings() -> list[str]:
    out = []
    for label, path in (("The tool folder", storage.APP), ("Your data folder", storage.data_root(must_exist=False))):
        svc = system.sync_service(path)
        if svc:
            out.append(f"{label} ({path}) is inside {svc}: copies of your data are kept in that cloud account, "
                       "and deleting here may not delete them there.")
    return list(dict.fromkeys(out))


# ------------------------------------------------------------------ gentle clean-ups
class InUse(Exception):
    pass


def log_out(names: list[str] | None = None) -> list[str]:
    """Deletes saved website logins. Returns the profiles that were logged out."""
    done = []
    for n in names or storage.list_profiles():
        b = storage.Profile(n).browser
        if not b.exists():
            continue
        if system.browser_in_use(b):
            raise InUse(f"A browser window opened by Job Hunter for '{n}' is still open. Close it and try again.")
        files.remove(b)
        done.append(n)
    return done


def clear_history(name: str, make_backup: bool = True) -> dict:
    """Deletes a profile's jobs, gigs, applications and reports; keeps the resume and settings."""
    p = storage.Profile(name)
    counts = {"jobs": 0, "gigs": 0}
    if p.db.exists():
        try:
            con = sqlite3.connect(p.db)
            counts = {"jobs": con.execute("SELECT COUNT(*) FROM jobs").fetchone()[0],
                      "gigs": con.execute("SELECT COUNT(*) FROM gigs").fetchone()[0]}
            con.close()
        except sqlite3.Error:
            pass
    if make_backup:
        backup.backup_profile(name, "clear-history")
    files.remove(p.db)
    for sub in ("applications", "gigs", "report.html"):
        files.remove(p.out / sub)
    return counts
