# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Automatic backups taken before risky profile actions (delete, rename, clear history).

Saved as zips in <data>/backups/, keeping the newest KEEP per profile. Saved logins are never
backed up. Panic delete / reset removes the backups too, on purpose.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from jobhunter.core import files, storage

KEEP = 3
SKIP = ("browser-profile", "__pycache__", ".DS_Store")


def backup_profile(name: str, reason: str) -> Path | None:
    prof = storage.Profile(name)
    if not prof.dir.exists():
        return None
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    z = storage.backups_dir() / f"{name}--{reason}--{stamp}.zip"
    files.zip_paths([(prof.dir, name)], z, skip_names=SKIP)
    prune(name)
    return z


def list_backups(name: str | None = None) -> list[Path]:
    d = storage.backups_dir()
    if not d.exists():
        return []
    found = [p for p in d.glob("*.zip") if name is None or p.name.startswith(f"{name}--")]
    return sorted(found, key=lambda p: p.stat().st_mtime, reverse=True)


def prune(name: str) -> None:
    for old in list_backups(name)[KEEP:]:
        old.unlink(missing_ok=True)
