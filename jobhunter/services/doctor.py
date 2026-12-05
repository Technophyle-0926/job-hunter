# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""`jh doctor`: checks that everything needed is installed and the settings are valid.
Returns a list of Check results; interface/menus/system.py draws them."""
from __future__ import annotations

import importlib
import json
import platform
import sys
from dataclasses import dataclass

from jobhunter.core import config, db, storage
from jobhunter.features import ai
from jobhunter.services import privacy

OK, OPTIONAL, FIX, WARN = "ok", "optional", "fix", "warn"
PACKAGES = [("typer", "typer"), ("rich", "rich"), ("questionary", "questionary"), ("yaml", "PyYAML"),
            ("ruamel.yaml", "ruamel.yaml"), ("playwright", "playwright"), ("pdfplumber", "pdfplumber"),
            ("docx", "python-docx"), ("phonenumbers", "phonenumbers"), ("jobspy", "python-jobspy")]


@dataclass
class Check:
    name: str
    status: str
    message: str


def header() -> str:
    from jobhunter import CREDIT, __version__
    return f"{CREDIT} · v{__version__} · {platform.system()} {platform.release()} · Python {platform.python_version()}"


def chromium() -> Check:
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            b = pw.chromium.launch(headless=True)
            v = b.version
            b.close()
        return Check("Browser (PDFs, autofill)", OK, f"Chromium {v}")
    except Exception as e:
        return Check("Browser (PDFs, autofill)", FIX,
                     f"not ready ({type(e).__name__}). Fix: {sys.executable} -m playwright install chromium")


def run_checks(include_browser: bool = True) -> list[Check]:
    out: list[Check] = []
    add = lambda *a: out.append(Check(*a))  # noqa: E731
    add("Python", OK if sys.version_info >= (3, 11) else FIX,
        platform.python_version() + ("" if sys.version_info >= (3, 11) else " (3.11 or newer needed)"))
    missing = []
    for mod, pkg in PACKAGES:
        try:
            importlib.import_module(mod)
        except Exception:
            missing.append(pkg)
    add("Python packages", FIX if missing else OK,
        f"missing {', '.join(missing)}. Fix: {sys.executable} -m pip install -e ." if missing else "all installed")
    if include_browser:
        out.append(chromium())
    found = ai.detect_all()
    add("AI helpers", OK if found else OPTIONAL, ", ".join(ai.NAMES[p] for p in found) if found else
        "none found. Everything still works; AI only improves tailoring and proposals.")

    try:
        root = storage.data_root()
        add("Data folder", OK, f"{root}" + (" (portable)" if storage.is_portable() else ""))
    except storage.DataNotConnected as e:
        add("Data folder", FIX, str(e))
        return out
    for w in privacy.sync_warnings():
        add("Cloud sync", WARN, w)
    try:
        config.load(need_profile=False)
        add("config.yaml", OK, "valid")
    except config.ConfigError as e:
        add("config.yaml", FIX, str(e))
    names, active = storage.list_profiles(), storage.active_name()
    if active:
        add("Profile", OK, f"active: {active} (of {', '.join(names)})")
    else:
        add("Profile", FIX, "none selected: jh profile use NAME" if names
            else "none yet: convert a resume (jh resume convert FILE)")
    if active:
        prof = storage.Profile(active)
        try:
            config.load(prof)
            add("profile.yaml", OK, "valid")
        except config.ConfigError as e:
            add("profile.yaml", FIX, str(e))
        if prof.resume.exists():
            from jobhunter.features.resume import schema
            try:
                errs, warns = schema.problems(json.loads(prof.resume.read_text(encoding="utf-8")))
                add("resume.json", FIX if errs else OK,
                    "; ".join(errs) or (f"{len(warns)} suggestion(s)" if warns else "complete"))
            except Exception as e:
                add("resume.json", FIX, f"unreadable: {e}")
        else:
            add("resume.json", FIX, "missing: convert a resume")
        try:
            con = db.connect(prof)
            n = con.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
            g = con.execute("SELECT COUNT(*) FROM gigs").fetchone()[0]
            add("Database", OK, f"{n} jobs, {g} gigs")
        except Exception as e:
            add("Database", FIX, str(e))
    try:
        test = storage.data_root() / ".jh-write-test"
        test.write_text("x")
        test.unlink()
        add("Data folder writable", OK, "yes")
    except OSError as e:
        add("Data folder writable", FIX, str(e))
    return out


def redact(text: str) -> str:
    """Hides names and paths so the report can be pasted into a public bug report."""
    import getpass
    from pathlib import Path

    from jobhunter.services import profiles as prof_service
    swaps = [(str(Path.home()), "~"), (str(storage.APP), "<tool folder>")]
    try:
        swaps.append((str(storage.data_root(must_exist=False)), "<data folder>"))
    except Exception:
        pass
    for i, name in enumerate(storage.list_profiles(), 1):
        try:
            person = prof_service.info(name).person
        except Exception:
            person = ""
        swaps += [(person, f"<person {i}>"), (name, f"<profile {i}>")]
    try:
        swaps.append((getpass.getuser(), "<user>"))
    except Exception:
        pass
    for old, new in sorted((s for s in swaps if s[0] and len(s[0]) > 2), key=lambda s: -len(s[0])):
        text = text.replace(old, new)
    return text


def report(include_browser: bool = True) -> str:
    """Plain-text report with names and paths hidden (`jh doctor --share`)."""
    checks = "\n".join(f"[{c.status}] {c.name}: {c.message}" for c in run_checks(include_browser))
    return header() + "\n\n" + redact(checks)

