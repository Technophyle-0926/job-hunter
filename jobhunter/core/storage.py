# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Where everything lives. Every other module asks this one for paths, so the data can move
(portable mode) and the privacy tools can find all of it.

Two locations:
  APP   the tool folder: code, config.yaml (shared defaults), .venv. Holds no personal data.
  data  the data folder: profiles, state, logs, .env, backups, share packs. By default the same
        folder as APP. It moves when `.jh-location` (in APP) points elsewhere, e.g. a USB drive,
        or when the JH_DATA environment variable is set (used by tests).

Inside the data folder:
  profiles/<name>/profile.yaml   personal settings (override config.yaml)
  profiles/<name>/resume.json    the resume (source of truth)
  profiles/<name>/NOTES.md       private notes for that person (optional)
  profiles/<name>/jobs.db        jobs and gigs
  profiles/<name>/browser-profile/  saved logins for the autofill browser
  profiles/<name>/out/           built resumes, applications, gigs, reports
  .jh-state.json  logs/  .env  backups/  share/
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
CONFIG = APP / "config.yaml"
POINTER = APP / ".jh-location"
ENV_DATA = "JH_DATA"
ENV_PROFILE = "JH_PROFILE"


class DataNotConnected(Exception):
    """The data folder was moved to a drive that isn't connected."""


def pointer_target() -> Path | None:
    """Where `.jh-location` says the data is, or None when the data is in the tool folder."""
    try:
        text = POINTER.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return Path(text).expanduser() if text else None


def data_root(must_exist: bool = True) -> Path:
    env = os.environ.get(ENV_DATA)
    if env:
        return Path(env).expanduser()
    target = pointer_target()
    if target is None:
        return APP
    if must_exist and not target.exists():
        raise DataNotConnected(f"Your data is set to live in {target}, which isn't connected. "
                               "Plug in the drive, or run `jh data move --back` after reconnecting it.")
    return target


def is_portable() -> bool:
    return os.environ.get(ENV_DATA) is None and pointer_target() is not None


def profiles_dir() -> Path:
    return data_root() / "profiles"


def state_file() -> Path:
    return data_root() / ".jh-state.json"


def logs_dir() -> Path:
    return data_root() / "logs"


def env_file() -> Path:
    return data_root() / ".env"


def backups_dir() -> Path:
    return data_root() / "backups"


def share_dir() -> Path:
    return data_root() / "share"


def temp_dir() -> Path:
    """Scratch files (previews) that are safe to delete any time."""
    return Path(tempfile.gettempdir()) / "jobhunter"


DATA_ITEMS = ("profiles", ".jh-state.json", "logs", ".env", "backups", "share")
"""Everything Job Hunter keeps in the data folder (moved by portable mode, removed by reset)."""


# ------------------------------------------------------------------ profiles
def slugify(s: str, n: int = 40) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")[:n] or "profile"


@dataclass(frozen=True)
class Profile:
    name: str

    @property
    def dir(self) -> Path:
        return profiles_dir() / self.name

    @property
    def settings(self) -> Path:
        return self.dir / "profile.yaml"

    @property
    def resume(self) -> Path:
        return self.dir / "resume.json"

    @property
    def notes(self) -> Path:
        return self.dir / "NOTES.md"

    @property
    def db(self) -> Path:
        return self.dir / "jobs.db"

    @property
    def out(self) -> Path:
        return self.dir / "out"

    @property
    def browser(self) -> Path:
        return self.dir / "browser-profile"

    def exists(self) -> bool:
        return self.resume.exists() or self.settings.exists()


def list_profiles() -> list[str]:
    d = profiles_dir()
    if not d.exists():
        return []
    return sorted(p.name for p in d.iterdir()
                  if p.is_dir() and not p.name.startswith(".") and Profile(p.name).exists())


def _state() -> dict:
    try:
        return json.loads(state_file().read_text(encoding="utf-8"))
    except Exception:
        return {}


def saved_active() -> str | None:
    """The profile saved as active (ignores the JH_PROFILE override)."""
    return _state().get("profile")


def set_active(name: str | None) -> None:
    st = _state()
    if name:
        st["profile"] = name
    else:
        st.pop("profile", None)
    f = state_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(st, indent=2), encoding="utf-8")


def active_name() -> str | None:
    """JH_PROFILE env var > last chosen profile > the only profile there is."""
    env = os.environ.get(ENV_PROFILE)
    if env:
        return env
    names = list_profiles()
    st = _state().get("profile")
    if st in names:
        return st
    return names[0] if len(names) == 1 else None


def active() -> Profile | None:
    n = active_name()
    return Profile(n) if n else None
