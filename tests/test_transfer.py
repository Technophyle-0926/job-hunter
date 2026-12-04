# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
import zipfile

import pytest

from jobhunter.core import storage
from jobhunter.services import transfer

from .test_privacy import _seed

PW = "correct horse battery"


@pytest.fixture
def sam(add_profile, fake_tool):
    prof = add_profile("sam")
    _seed(prof)
    (prof.browser / "Cookies").write_text("session")
    (prof.out / "applications" / "0001-acme" / "cover.md").write_text("Dear Acme")
    (prof.out / "report.html").write_text("rebuildable")
    (fake_tool / "HANDOFF.md").write_text("owner notes")
    storage.env_file().write_text("GEMINI_API_KEY=test")
    storage.set_active("sam")
    return prof


def _move_to_new_computer(tmp_path, monkeypatch, fake_tool):
    """Empty data folder and tool folder, as on a freshly installed laptop."""
    new_data = tmp_path / "new-data"
    new_data.mkdir()
    monkeypatch.setenv(storage.ENV_DATA, str(new_data))
    (fake_tool / "HANDOFF.md").unlink()
    return new_data


def test_round_trip(sam, tmp_path, monkeypatch, fake_tool):
    out, s = transfer.export(tmp_path / "usb", PW, include_keys=True)
    assert out.suffix == ".jhbackup" and s.profiles["sam"]["jobs"] == 1 and s.keys
    with zipfile.ZipFile(out) as z:
        assert z.namelist() == ["payload.zip"], "profile names must not be visible without the password"
    _move_to_new_computer(tmp_path, monkeypatch, fake_tool)
    opened = transfer.open_file(out, PW)
    r = transfer.apply(opened)
    opened.close()
    p = storage.Profile("sam")
    assert r.imported == {"sam": "sam"} and not r.mismatched
    assert p.resume.exists() and p.db.exists() and (p.out / "applications" / "0001-acme" / "cover.md").exists()
    assert not p.browser.exists(), "logins never travel"
    assert not (p.out / "report.html").exists(), "rebuildable files are left out"
    assert (fake_tool / "HANDOFF.md").read_text() == "owner notes"
    assert storage.env_file().read_text() == "GEMINI_API_KEY=test"
    assert storage.saved_active() == "sam"


def test_keys_only_when_asked(sam, tmp_path, monkeypatch, fake_tool):
    out, s = transfer.export(tmp_path, PW)
    _move_to_new_computer(tmp_path, monkeypatch, fake_tool)
    opened = transfer.open_file(out, PW)
    transfer.apply(opened)
    opened.close()
    assert not storage.env_file().exists()


def test_wrong_password_and_damage(sam, tmp_path):
    out, _ = transfer.export(tmp_path, PW)
    with pytest.raises(transfer.TransferError, match="Wrong password"):
        transfer.open_file(out, "not the password")
    bad = tmp_path / "bad.jhbackup"
    bad.write_bytes(out.read_bytes()[:200])
    with pytest.raises(transfer.TransferError):
        transfer.open_file(bad, PW)
    with pytest.raises(transfer.TransferError):
        transfer.export(tmp_path, "short")


def test_existing_profile_choices(sam, tmp_path):
    out, _ = transfer.export(tmp_path, PW)
    storage.Profile("sam").settings.write_text("profile: {}\n# changed here\n")
    opened = transfer.open_file(out, PW)
    assert opened.conflicts() == ["sam"]
    r = transfer.apply(opened, {"sam": transfer.KEEP_BOTH}, restore_notes=False, restore_keys=False)
    assert r.imported["sam"] != "sam" and "# changed here" in storage.Profile("sam").settings.read_text()
    r = transfer.apply(opened, {"sam": transfer.SKIP}, restore_notes=False, restore_keys=False)
    assert r.skipped == ["sam"]
    r = transfer.apply(opened, {"sam": transfer.REPLACE}, restore_notes=False, restore_keys=False)
    assert r.backups and "# changed here" not in storage.Profile("sam").settings.read_text()
    opened.close()


def test_update_explains_missing_login(monkeypatch):
    import subprocess

    from jobhunter.services import update

    def fake_run(cmd, **kw):
        assert kw["env"]["GIT_TERMINAL_PROMPT"] == "0"
        return subprocess.CompletedProcess(cmd, 128, "", "fatal: could not read Username for 'https://github.com'")
    monkeypatch.setattr(update.subprocess, "run", fake_run)
    with pytest.raises(update.UpdateError, match="GitHub Desktop"):
        update._git("fetch")
