# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Move everything to another computer in one password-protected file (`jh data export` / `jh data import`).

The file is a standard AES-256 zip (opens in 7-Zip or Keka too). Inside it is a single `payload.zip`, so
even the file names (which include profile names) are encrypted. The payload holds a manifest with a
SHA-256 for every file and per-profile counts, checked again after importing.

Included: every profile (resume, settings, NOTES.md, jobs database, applications, gig proposals), the
active-profile setting, local notes in the tool folder (HANDOFF.md, .private-words) and, only if asked,
API keys (.env).
Never included: saved website logins (they are tied to this computer), logs, backups, share packs, built
files that can be made again.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import tempfile
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from jobhunter import __version__
from jobhunter.core import files, storage
from jobhunter.services import backup, profiles

SUFFIX = ".jhbackup"
FORMAT = 1
MIN_PASSWORD = 8
PROFILE_SKIP = {"browser-profile", "__pycache__", ".DS_Store"}
OUT_KEEP = ("applications", "gigs")           # inside out/: everything else is rebuilt on demand
LOCAL_NOTES = ("HANDOFF.md", ".private-words")  # owner's notes kept in the tool folder (never in git)


class TransferError(Exception):
    """Wrong password, damaged file, or not a Job Hunter transfer file."""


@dataclass
class Summary:
    profiles: dict[str, dict] = field(default_factory=dict)   # name -> {"jobs", "applied", "gigs"}
    notes: list[str] = field(default_factory=list)
    keys: bool = False
    files: int = 0
    size: int = 0


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _counts(name: str) -> dict:
    i = profiles.info(name)
    return {"jobs": i.jobs, "applied": i.applied, "gigs": i.gigs}


def _profile_files(prof: storage.Profile):
    """(path, relative name) for everything worth moving in a profile."""
    for p in sorted(prof.dir.rglob("*")):
        if not p.is_file() or any(part in PROFILE_SKIP for part in p.relative_to(prof.dir).parts):
            continue
        rel = p.relative_to(prof.dir)
        if rel.parts[0] == "out" and (len(rel.parts) < 3 or rel.parts[1] not in OUT_KEEP):
            continue
        if p.suffix in (".db-wal", ".db-shm", ".db-journal"):
            continue
        yield p, rel.as_posix()


def _snapshot_db(src: Path, dst: Path) -> None:
    """A consistent copy of a SQLite database, even if it's open elsewhere."""
    s, d = sqlite3.connect(src), sqlite3.connect(dst)
    try:
        s.backup(d)
    finally:
        d.close()
        s.close()


# ------------------------------------------------------------------ export
def export(dest_dir: Path, password: str, include_keys: bool = False, names: list[str] | None = None) -> tuple[Path, Summary]:
    import pyzipper

    if len(password) < MIN_PASSWORD:
        raise TransferError(f"Use a password of at least {MIN_PASSWORD} characters.")
    names = names or storage.list_profiles()
    if not names:
        raise TransferError("There are no profiles to export.")
    dest_dir = Path(dest_dir).expanduser()
    dest_dir.mkdir(parents=True, exist_ok=True)
    out = dest_dir / f"JobHunter-transfer-{datetime.now():%Y%m%d-%H%M}{SUFFIX}"
    work = Path(tempfile.mkdtemp(prefix="jh-export-", dir=_tmp()))
    summary, checks = Summary(keys=include_keys), {}
    try:
        payload = work / "payload.zip"
        with zipfile.ZipFile(payload, "w", zipfile.ZIP_DEFLATED) as z:
            def add(path: Path, arc: str) -> None:
                z.write(path, arc)
                checks[arc] = _sha(path)
                summary.files += 1
                summary.size += path.stat().st_size

            for name in names:
                prof = storage.Profile(name)
                summary.profiles[name] = _counts(name)
                for p, rel in _profile_files(prof):
                    if p.suffix == ".db":
                        snap = work / f"{name}-{p.name}"
                        _snapshot_db(p, snap)
                        add(snap, f"profiles/{name}/{rel}")
                    else:
                        add(p, f"profiles/{name}/{rel}")
            for n in LOCAL_NOTES:
                if (storage.APP / n).exists():
                    add(storage.APP / n, f"local/{n}")
                    summary.notes.append(n)
            if include_keys and storage.env_file().exists():
                add(storage.env_file(), "keys/.env")
            elif include_keys:
                summary.keys = False
            manifest = {"format": FORMAT, "kind": "transfer", "app_version": __version__,
                        "created": datetime.now().isoformat(timespec="seconds"),
                        "active": storage.saved_active(), "profiles": summary.profiles,
                        "notes": summary.notes, "keys": summary.keys, "sha256": checks}
            z.writestr("manifest.json", json.dumps(manifest, indent=2))
        with pyzipper.AESZipFile(out, "w", compression=pyzipper.ZIP_STORED, encryption=pyzipper.WZ_AES) as enc:
            enc.setpassword(password.encode("utf-8"))
            enc.setencryption(pyzipper.WZ_AES, nbits=256)
            enc.write(payload, "payload.zip")
    finally:
        files.remove(work)
    return out, summary


# ------------------------------------------------------------------ import
@dataclass
class Opened:
    manifest: dict
    folder: Path            # extracted payload (delete with close())

    @property
    def profiles(self) -> dict[str, dict]:
        return self.manifest.get("profiles", {})

    def conflicts(self) -> list[str]:
        return [n for n in self.profiles if storage.Profile(n).dir.exists()]

    def close(self) -> None:
        files.remove(self.folder)


def open_file(path: Path, password: str) -> Opened:
    """Decrypts and checks the file. Raises TransferError on a wrong password or damage."""
    import pyzipper

    path = Path(path).expanduser()
    if not path.exists():
        raise TransferError(f"File not found: {path}")
    work = Path(tempfile.mkdtemp(prefix="jh-import-", dir=_tmp()))
    try:
        try:
            with pyzipper.AESZipFile(path) as enc:
                enc.setpassword(password.encode("utf-8"))
                (work / "payload.zip").write_bytes(enc.read("payload.zip"))
        except RuntimeError as e:
            raise TransferError("Wrong password.") from e
        except (zipfile.BadZipFile, pyzipper.BadZipFile, KeyError, OSError, ValueError) as e:
            raise TransferError("This isn't a Job Hunter transfer file, or it is damaged.") from e
        files.safe_extract(work / "payload.zip", work / "data")
        try:
            manifest = json.loads((work / "data" / "manifest.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise TransferError("The transfer file has no manifest.") from e
        if manifest.get("kind") != "transfer":
            raise TransferError("This isn't a Job Hunter transfer file.")
        if manifest.get("format", 0) > FORMAT:
            raise TransferError("This file was made by a newer Job Hunter. Run `jh update` first.")
        bad = [arc for arc, sha in manifest.get("sha256", {}).items()
               if not (work / "data" / arc).exists() or _sha(work / "data" / arc) != sha]
        if bad:
            raise TransferError(f"{len(bad)} file(s) are damaged (checksum mismatch), e.g. {bad[0]}.")
        return Opened(manifest, work / "data")
    except Exception:
        files.remove(work)
        raise


REPLACE, KEEP_BOTH, SKIP = "replace", "both", "skip"


@dataclass
class ImportResult:
    imported: dict[str, str] = field(default_factory=dict)    # name in file -> name used here
    skipped: list[str] = field(default_factory=list)
    backups: list[Path] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    keys: bool = False
    mismatched: list[str] = field(default_factory=list)       # counts differ after import


def apply(opened: Opened, choices: dict[str, str] | None = None, restore_notes: bool = True,
          restore_keys: bool = True) -> ImportResult:
    """Copies the opened file's data in. choices: profile name -> replace | both | skip (for existing ones)."""
    choices = choices or {}
    res, src = ImportResult(), opened.folder
    for name in opened.profiles:
        action = choices.get(name, REPLACE) if storage.Profile(name).dir.exists() else REPLACE
        if action == SKIP:
            res.skipped.append(name)
            continue
        target = name
        if storage.Profile(name).dir.exists():
            if action == KEEP_BOTH:
                target = profiles.unique_name(name)
            else:
                z = backup.backup_profile(name, "before-import")
                if z:
                    res.backups.append(z)
                files.remove(storage.Profile(name).dir)
        dst = storage.Profile(target).dir
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src / "profiles" / name, dst)
        res.imported[name] = target
        if _counts(target) != opened.profiles[name]:
            res.mismatched.append(target)
    if restore_notes:
        for n in opened.manifest.get("notes", []):
            dst = storage.APP / n
            if dst.exists():
                dst = dst.with_name(f"{dst.stem}.imported{dst.suffix or ''}")
            shutil.copyfile(src / "local" / n, dst)
            res.notes.append(dst.name)
    if restore_keys and opened.manifest.get("keys") and (src / "keys" / ".env").exists():
        env = storage.env_file()
        if env.exists():
            backup_env = env.with_name(".env.before-import")
            shutil.copyfile(env, backup_env)
        env.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / "keys" / ".env", env)
        res.keys = True
    active = opened.manifest.get("active")
    if active in res.imported and not storage.saved_active():
        storage.set_active(res.imported[active])
    return res


def _tmp() -> Path:
    d = storage.temp_dir()
    d.mkdir(parents=True, exist_ok=True)
    return d
