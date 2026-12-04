# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Every test runs against a temporary data folder (JH_DATA), so real profiles are never read or changed."""
import shutil
from pathlib import Path

import pytest

from jobhunter.core import config, storage

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def no_system_side_effects(monkeypatch):
    """Tests must never touch the real crontab / Task Scheduler, the `jh` shortcut or the clipboard."""
    from jobhunter.core import system
    from jobhunter.services import schedule, shortcut
    monkeypatch.setattr(schedule, "status", lambda: [])
    monkeypatch.setattr(schedule, "remove", lambda: 0)
    monkeypatch.setattr(schedule, "install", lambda: None)
    monkeypatch.setattr(shortcut, "find", lambda: None)
    monkeypatch.setattr(shortcut, "remove", lambda: False)
    monkeypatch.setattr(system, "copy_to_clipboard", lambda text: True)
    monkeypatch.setattr(system, "clear_clipboard_if_ours", lambda: False)


@pytest.fixture
def fake_tool(tmp_path, monkeypatch):
    """A throwaway 'tool folder' so destroy / portable tests never point at the real one."""
    app = tmp_path / "tool"
    (app / "jobhunter" / "core").mkdir(parents=True)
    (app / "jobhunter" / "core" / "storage.py").write_text("# fake")
    (app / "pyproject.toml").write_text('[project]\nname = "jobhunter"\n')
    monkeypatch.setattr(storage, "APP", app)
    monkeypatch.setattr(storage, "POINTER", app / ".jh-location")
    monkeypatch.setattr(storage, "temp_dir", lambda: tmp_path / "tmp-jobhunter")
    return app


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    d = tmp_path / "data"
    d.mkdir()
    monkeypatch.setenv(storage.ENV_DATA, str(d))
    monkeypatch.delenv(storage.ENV_PROFILE, raising=False)
    return d


@pytest.fixture
def add_profile(data_dir):
    """Copies a fixture profile (tests/fixtures/profiles/<name>) into the temp data folder."""
    def _add(name: str = "sam", as_name: str | None = None) -> storage.Profile:
        dest = storage.profiles_dir() / (as_name or name)
        shutil.copytree(FIX / "profiles" / name, dest)
        return storage.Profile(as_name or name)
    return _add


@pytest.fixture
def sam_cfg(add_profile):
    return config.load(add_profile("sam"))
