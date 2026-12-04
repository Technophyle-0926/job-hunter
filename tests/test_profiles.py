# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
import pytest

from jobhunter.core import storage
from jobhunter.services import backup, profiles
from jobhunter.services.profiles import ProfileError


def test_blank_copy_rename_tag_delete(add_profile):
    p = profiles.create_blank("Jane", {"name": "Jane Doe", "title": "Data Analyst", "email": "jane@example.com"})
    assert p.name == "jane" and p.resume.exists() and p.settings.exists()
    with pytest.raises(ProfileError):
        profiles.create_blank("jane", {"name": "x"})

    add_profile("sam")
    (storage.Profile("sam").browser).mkdir()
    c = profiles.copy("sam", "sam-fullstack")
    assert c.resume.exists() and not c.browser.exists() and not c.db.exists()
    assert profiles.get_tag("sam-fullstack") == "copy of sam"

    profiles.use("sam")
    r = profiles.rename("sam", "samuel")
    assert r.dir.exists() and not storage.Profile("sam").dir.exists()
    assert storage.active_name() == "samuel"
    assert backup.list_backups("sam")

    profiles.set_tag("samuel", "Flutter roles")
    assert profiles.info("samuel").tag == "Flutter roles"

    z = profiles.delete("samuel")
    assert z and z.exists() and not storage.Profile("samuel").dir.exists()
    assert storage.saved_active() is None or storage.saved_active() != "samuel"


def test_export_import_round_trip(add_profile, tmp_path):
    add_profile("sam")
    (storage.Profile("sam").browser / "Cookies").parent.mkdir(parents=True)
    (storage.Profile("sam").browser / "Cookies").write_text("secret")
    z = profiles.export("sam", tmp_path)
    p = profiles.import_zip(z, "sam-copy")
    assert p.resume.read_text() == storage.Profile("sam").resume.read_text()
    assert not p.browser.exists(), "logins are left out unless asked for"


def test_backups_keep_three(add_profile):
    add_profile("sam")
    for i in range(5):
        backup.backup_profile("sam", f"t{i}")
    assert len(backup.list_backups("sam")) == backup.KEEP
