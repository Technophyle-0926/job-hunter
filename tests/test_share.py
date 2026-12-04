# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
import json
import zipfile

import pytest

from jobhunter.core import storage
from jobhunter.services import share

from .test_privacy import _seed


@pytest.fixture
def sam_with_jobs(add_profile):
    prof = add_profile("sam")
    _seed(prof)
    (prof.out / "applications" / "0001-acme" / "Sam_Patel_Resume.pdf").write_bytes(b"%PDF-1.4 fake")
    (prof.out / "applications" / "0001-acme" / "answers.md").write_text("Expected CTC: 6 LPA")
    return prof


def test_share_html_text_pack(sam_with_jobs):
    r = share.build(share.ShareOptions(profile="sam", formats=("html", "text", "pack"), resume=False))
    names = [f.name for f in r.files]
    assert r.jobs == 1 and "Sam_Patel_Jobs.html" in names and "Sam_Patel.jhshare" in names
    page = (r.folder / "Sam_Patel_Jobs.html").read_text()
    assert "Flutter Developer" in page and "Acme Apps" in page and "localStorage" in page
    assert "Flutter Developer at Acme Apps" in r.text
    assert (r.folder / "files" / "0001-acme" / "Sam_Patel_Resume.pdf").exists()
    assert not (r.folder / "files" / "0001-acme" / "answers.md").exists(), "answer sheets hold salary: never shared"
    with zipfile.ZipFile(r.folder / "Sam_Patel.jhshare") as z:
        settings = z.read("profile.yaml").decode()
        assert "expected_ctc_lpa" not in settings and "notice_period_days" not in settings
        assert json.loads(z.read("jobs.json"))[0]["company"] == "Acme Apps"
    assert r.zip_path.exists()


def test_private_only_when_asked(sam_with_jobs):
    r = share.build(share.ShareOptions(profile="sam", formats=("pack",), include_private=True, resume=False))
    with zipfile.ZipFile(r.folder / "Sam_Patel.jhshare") as z:
        assert "expected_ctc_lpa" in z.read("profile.yaml").decode()


def test_import_pack_creates_and_merges(sam_with_jobs):
    r = share.build(share.ShareOptions(profile="sam", formats=("pack",), resume=False))
    pack = r.folder / "Sam_Patel.jhshare"
    res = share.import_pack(pack, name="sam-received")
    assert res.created and res.jobs_added == 1
    again = share.import_pack(pack, into="sam-received")
    assert not again.created and again.jobs_added == 0, "duplicates are skipped"
    assert storage.Profile("sam-received").resume.exists()


def test_nothing_to_share(add_profile):
    add_profile("sam")
    with pytest.raises(share.ShareError):
        share.build(share.ShareOptions(profile="sam", resume=False))


@pytest.mark.slow
def test_share_pdf(sam_with_jobs):
    r = share.build(share.ShareOptions(profile="sam", formats=("html", "pdf"), resume=False))
    assert (r.folder / "Sam_Patel_Jobs.pdf").stat().st_size > 1000
    assert "localStorage" in (r.folder / "Sam_Patel_Jobs.html").read_text(), "interactive page kept next to the PDF"
