# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Operating-system helpers that work the same on macOS, Windows and Linux."""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import webbrowser
from pathlib import Path

from jobhunter.core import storage

IS_WINDOWS = os.name == "nt"
IS_MAC = sys.platform == "darwin"


# ------------------------------------------------------------------ clipboard
def _clip_marker() -> Path:
    return storage.temp_dir() / "clipboard.sha1"


def _digest(text: str) -> str:
    return hashlib.sha1(text.strip().encode("utf-8")).hexdigest()


def _write_clipboard(text: str) -> bool:
    try:
        if IS_MAC:
            subprocess.run(["pbcopy"], input=text, text=True, check=True)
        elif IS_WINDOWS:
            subprocess.run(["powershell", "-NoProfile", "-Command", "Set-Clipboard -Value ([Console]::In.ReadToEnd())"],
                           input=text, text=True, encoding="utf-8", check=True)
        else:
            for cmd in (["wl-copy"], ["xclip", "-selection", "clipboard"]):
                try:
                    subprocess.run(cmd, input=text, text=True, check=True)
                    return True
                except Exception:
                    continue
            return False
        return True
    except Exception:
        return False


def read_clipboard() -> str | None:
    try:
        if IS_MAC:
            cmd = ["pbpaste"]
        elif IS_WINDOWS:
            cmd = ["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"]
        else:
            cmd = ["wl-paste"] if subprocess.run(["which", "wl-paste"], capture_output=True).returncode == 0 \
                else ["xclip", "-selection", "clipboard", "-o"]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=10)
        return r.stdout if r.returncode == 0 else None
    except Exception:
        return None


def copy_to_clipboard(text: str) -> bool:
    """Copies text and remembers a fingerprint of it (not the text), so a reset can clear it later."""
    ok = _write_clipboard(text)
    if ok:
        try:
            _clip_marker().parent.mkdir(parents=True, exist_ok=True)
            _clip_marker().write_text(_digest(text), encoding="utf-8")
        except OSError:
            pass
    return ok


def clear_clipboard_if_ours() -> bool:
    """Empties the clipboard only if it still holds the last text Job Hunter copied. Returns True if cleared."""
    try:
        mark = _clip_marker().read_text(encoding="utf-8").strip()
    except OSError:
        return False
    current = read_clipboard()
    if current is None or _digest(current) != mark:
        return False
    return _write_clipboard(" ")


# ------------------------------------------------------------------ opening things
def open_path(p: Path) -> None:
    """Opens a file or folder with the system's default app."""
    p = Path(p)
    try:
        if IS_WINDOWS:
            os.startfile(str(p))  # type: ignore[attr-defined]
        elif IS_MAC:
            subprocess.run(["open", str(p)], check=False)
        else:
            subprocess.run(["xdg-open", str(p)], check=False)
    except Exception:
        webbrowser.open(p.resolve().as_uri())


# ------------------------------------------------------------------ environment checks
def sync_service(path: Path) -> str | None:
    """Name of the cloud sync service whose folder contains `path` (iCloud, OneDrive, Dropbox, Google Drive)."""
    p = str(Path(path).resolve()).lower().replace("\\", "/")
    home = str(Path.home()).lower().replace("\\", "/")
    checks = [
        ("iCloud Drive", [f"{home}/library/mobile documents"]),
        ("OneDrive", [f"{home}/library/cloudstorage/onedrive", f"{home}/onedrive"]
         + [v.lower().replace("\\", "/") for k, v in os.environ.items() if k.lower().startswith("onedrive") and v]),
        ("Dropbox", [f"{home}/dropbox", f"{home}/library/cloudstorage/dropbox"]),
        ("Google Drive", [f"{home}/google drive", f"{home}/library/cloudstorage/googledrive"]),
        ("Box", [f"{home}/box", f"{home}/library/cloudstorage/box"]),
    ]
    for name, prefixes in checks:
        for x in prefixes:
            x = x.rstrip("/")
            if x and (p == x or p.startswith(x + "/") or (x.endswith(("onedrive", "dropbox", "googledrive", "box"))
                                                          and p.startswith(x))):
                return name
    if IS_MAC and p.startswith((f"{home}/desktop/", f"{home}/documents/")):
        # Desktop & Documents may be synced to iCloud; only flag it when that feature is on
        if (Path.home() / "Library" / "Mobile Documents" / "com~apple~CloudDocs" / "Desktop").exists():
            return "iCloud Drive (Desktop & Documents sync)"
    return None


def browser_in_use(profile_dir: Path) -> bool:
    """True when a Chrome/Edge/Chromium window is using this saved-logins folder right now."""
    d = Path(profile_dir)
    return any((d / n).exists() or (d / n).is_symlink() for n in ("SingletonLock", "lockfile"))


def playwright_cache() -> Path:
    """Where Playwright keeps its downloaded browsers (shared with other Playwright projects)."""
    env = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    if env and env != "0":
        return Path(env)
    if IS_WINDOWS:
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "ms-playwright"
    if IS_MAC:
        return Path.home() / "Library" / "Caches" / "ms-playwright"
    return Path.home() / ".cache" / "ms-playwright"
