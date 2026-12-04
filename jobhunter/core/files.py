# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""File helpers: sizes, zip archives, safe copy and delete (Windows read-only files included)."""
from __future__ import annotations

import os
import shutil
import stat
import zipfile
from pathlib import Path


def size_of(p: Path) -> int:
    """Bytes used by a file or folder (0 if missing). Symlinks are not followed."""
    p = Path(p)
    if p.is_symlink() or p.is_file():
        try:
            return p.lstat().st_size
        except OSError:
            return 0
    total = 0
    for root, _, names in os.walk(p):
        for n in names:
            try:
                total += os.lstat(os.path.join(root, n)).st_size
            except OSError:
                pass
    return total


def human(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} GB"


def count_files(p: Path) -> int:
    p = Path(p)
    if p.is_file():
        return 1
    return sum(len(names) for _, _, names in os.walk(p)) if p.exists() else 0


def _on_error(func, path, _exc):
    # Windows marks some files read-only (e.g. inside .git); make them writable and retry
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except OSError:
        raise


def remove(p: Path) -> None:
    """Deletes a file, link or folder. Missing paths are fine."""
    p = Path(p)
    if p.is_symlink() or p.is_file():
        p.unlink(missing_ok=True)
    elif p.exists():
        shutil.rmtree(p, onerror=_on_error)


def copy(src: Path, dst: Path) -> None:
    src, dst = Path(src), Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        shutil.copytree(src, dst, symlinks=True, dirs_exist_ok=True)
    else:
        shutil.copy2(src, dst)


def zip_paths(items: list[tuple[Path, str]], zip_path: Path, skip_names: tuple[str, ...] = ()) -> Path:
    """Writes a zip. items: (file or folder on disk, name inside the zip). skip_names: folder/file names to leave out."""
    zip_path = Path(zip_path)
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for src, arc in items:
            src = Path(src)
            if not src.exists():
                continue
            if src.is_file():
                z.write(src, arc)
                continue
            for root, dirs, names in os.walk(src):
                dirs[:] = [d for d in dirs if d not in skip_names]
                for n in names:
                    if n in skip_names:
                        continue
                    f = Path(root) / n
                    z.write(f, f"{arc}/{f.relative_to(src).as_posix()}")
    return zip_path


def safe_extract(zip_path: Path, dest: Path) -> list[Path]:
    """Extracts a zip, refusing entries that would land outside dest (zip-slip)."""
    dest = Path(dest).resolve()
    out = []
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            target = (dest / info.filename).resolve()
            if dest != target and dest not in target.parents:
                raise ValueError(f"Unsafe path in archive: {info.filename}")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)
            out.append(target)
    return out


def is_inside(child: Path, parent: Path) -> bool:
    try:
        Path(child).resolve().relative_to(Path(parent).resolve())
        return True
    except ValueError:
        return False
