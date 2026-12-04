# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Portable mode: keep all personal data in another folder (e.g. a USB drive) instead of the tool folder.

The tool folder then holds only `.jh-location` (the path). Unplug the drive and nothing personal is
left on the computer; Job Hunter says "data drive not connected" until it's back.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from jobhunter.core import files, storage, system

MARKER = ".jobhunter-data"


class MoveError(Exception):
    pass


@dataclass
class MoveResult:
    source: Path
    dest: Path
    moved: list[str]
    size: int


def status() -> tuple[Path, bool, bool]:
    """(data folder, is portable, is connected)."""
    target = storage.pointer_target()
    if target is None or not storage.is_portable():
        return storage.data_root(), False, True
    return target, True, target.exists()


def move(dest: Path | None) -> MoveResult:
    """Moves every data item to `dest`. dest=None moves it back into the tool folder."""
    back = dest is None
    dest = storage.APP if back else Path(dest).expanduser().resolve()
    try:
        src = storage.data_root()
    except storage.DataNotConnected as e:
        raise MoveError(str(e))
    if dest.resolve() == src.resolve():
        raise MoveError(f"Your data is already in {dest}.")
    if not back and files.is_inside(dest, storage.APP):
        raise MoveError("Choose a folder outside the tool folder (for example a USB drive).")
    clash = [n for n in storage.DATA_ITEMS if (dest / n).exists()]
    if clash:
        raise MoveError(f"{dest} already has Job Hunter data ({', '.join(clash)}). Choose an empty folder.")
    busy = [n for n in storage.list_profiles() if system.browser_in_use(storage.Profile(n).browser)]
    if busy:
        raise MoveError(f"Close the browser window Job Hunter opened (profile {', '.join(busy)}) first.")
    dest.mkdir(parents=True, exist_ok=True)
    moved, size = [], 0
    for name in storage.DATA_ITEMS:
        s = src / name
        if not s.exists():
            continue
        files.copy(s, dest / name)
        if files.count_files(dest / name) != files.count_files(s) or files.size_of(dest / name) != files.size_of(s):
            raise MoveError(f"Copying {name} didn't complete; nothing was deleted from {src}.")
        moved.append(name)
        size += files.size_of(s)
    # only now, with every copy verified, remove the originals and switch over
    for name in moved:
        files.remove(src / name)
    if back:
        storage.POINTER.unlink(missing_ok=True)
        if src != storage.APP:
            (src / MARKER).unlink(missing_ok=True)
            try:
                src.rmdir()  # only if empty
            except OSError:
                pass
    else:
        (dest / MARKER).write_text("This folder holds Job Hunter's personal data (see .jh-location in the tool folder).\n",
                                   encoding="utf-8")
        storage.POINTER.write_text(str(dest), encoding="utf-8")
    return MoveResult(src, dest, moved, size)
