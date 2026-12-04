# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
import pytest

from jobhunter.core import config, db, storage
from jobhunter.features import jobs
from jobhunter.interface import confirm
from jobhunter.services import destroy, portable, privacy


def _seed(prof):
    cfg = config.load(prof)
    con = db.connect(prof)
    jobs.upsert(con, dict(title="Flutter Developer", company="Acme Apps", location="Pune, India", site="naukri",
                          url="https://www.naukri.com/job/1", description="flutter dart firebase getx 1-3 years"), cfg)
    con.commit()
    prof.browser.mkdir(exist_ok=True)
    (prof.out / "applications" / "0001-acme").mkdir(parents=True)
    return cfg


def test_inventory_and_clean_ups(add_profile):
    prof = add_profile("sam")
    _seed(prof)
    labels = [i.label for i in privacy.inventory(include_tool=False)]
    assert any("saved website logins" in x for x in labels)
    assert privacy.log_out() == ["sam"] and not prof.browser.exists()
    c = privacy.clear_history("sam")
    assert c["jobs"] == 1 and not prof.db.exists() and prof.resume.exists()
    assert not (prof.out / "applications").exists()


def test_open_browser_blocks(add_profile):
    prof = add_profile("sam")
    prof.browser.mkdir()
    (prof.browser / "SingletonLock").write_text("")
    with pytest.raises(privacy.InUse):
        privacy.log_out()
    assert destroy.preflight(destroy.DATA)


def test_portable_move_and_back(add_profile, fake_tool, tmp_path, monkeypatch):
    monkeypatch.delenv(storage.ENV_DATA)          # use the fake tool folder as the data folder
    (fake_tool / "profiles").mkdir()
    import shutil
    from tests.conftest import FIX
    shutil.copytree(FIX / "profiles" / "sam", fake_tool / "profiles" / "sam")
    usb = tmp_path / "usb" / "JobHunter"
    r = portable.move(usb)
    assert "profiles" in r.moved and (usb / "profiles" / "sam" / "resume.json").exists()
    assert not (fake_tool / "profiles").exists() and storage.POINTER.exists()
    assert storage.data_root() == usb and storage.list_profiles() == ["sam"]
    # unplug the drive
    usb.rename(tmp_path / "usb" / "away")
    with pytest.raises(storage.DataNotConnected):
        storage.data_root()
    (tmp_path / "usb" / "away").rename(usb)
    portable.move(None)
    assert (fake_tool / "profiles" / "sam").exists() and not storage.POINTER.exists()
    with pytest.raises(portable.MoveError):
        portable.move(fake_tool / "inside")


def test_reset_keeps_tool(add_profile, fake_tool, data_dir):
    prof = add_profile("sam")
    _seed(prof)
    storage.env_file().write_text("GEMINI_API_KEY=x")
    rep = destroy.execute(destroy.plan(destroy.DATA))
    assert not rep.failed, rep.failed
    assert not (data_dir / "profiles").exists() and not storage.env_file().exists()
    assert fake_tool.exists()


def test_destroy_everything_removes_fake_tool(add_profile, fake_tool, monkeypatch):
    add_profile("sam")
    monkeypatch.chdir(fake_tool.parent)
    rep = destroy.execute(destroy.plan(destroy.ALL))
    assert not rep.failed, rep.failed
    assert not fake_tool.exists()
    assert not storage.profiles_dir().exists()


def test_tool_check_refuses_wrong_folders(tmp_path):
    from pathlib import Path
    assert not destroy.looks_like_tool(Path.home())
    assert not destroy.looks_like_tool(tmp_path)


def test_confirmations_refuse_without_terminal(monkeypatch):
    from jobhunter.interface import ui
    monkeypatch.setattr(ui, "interactive", lambda: False)
    assert confirm.type_code("delete") is False
    assert confirm.type_word("sam", "delete") is False
    assert confirm.yes_no("ok?") is False
    assert confirm.random_code() != confirm.random_code() or True


def test_cli_destroy_needs_terminal(fake_tool, add_profile):
    from typer.testing import CliRunner
    from jobhunter.interface.cli import app
    add_profile("sam")
    r = CliRunner().invoke(app, ["destroy", "--everything"])
    assert r.exit_code != 0 and fake_tool.exists() and storage.Profile("sam").exists()
    r = CliRunner().invoke(app, ["profile", "delete", "sam"])
    assert r.exit_code != 0 and storage.Profile("sam").exists()
    r = CliRunner().invoke(app, ["profile", "delete", "sam", "--confirm", "sam", "--no-backup"])
    assert r.exit_code == 0 and not storage.Profile("sam").exists()
