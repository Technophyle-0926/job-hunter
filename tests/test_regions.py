# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
import yaml

from jobhunter.core import config, regions
from jobhunter.services import profiles


def test_guess():
    assert regions.guess("Pune, India", "+91 90000 00000") == "IN"
    assert regions.guess("Austin, TX", "+1 555 000 0000") == "US"
    assert regions.guess("Toronto, Canada", "+1 555 000 0000") == "CA"
    assert regions.guess("London", "") == "GB"
    assert regions.guess("", "") == "IN"


def test_layers(add_profile):
    prof = add_profile("sam")
    cfg = config.load(prof)                      # no region set: India defaults
    assert "naukri" in cfg["search"]["sites"] and regions.of(cfg).code == "IN"
    assert regions.salary_text(6, cfg) == "6 LPA"
    config.save_profile_values(prof, {"profile": {"region": "US"}})
    cfg = config.load(prof)
    assert "zip_recruiter" in cfg["search"]["sites"] and cfg["search"]["country_indeed"] == "usa"
    assert regions.salary_text(85, cfg) == "85k USD per year"
    config.save_profile_values(prof, {"search": {"sites": ["linkedin"]}})
    assert config.load(prof)["search"]["sites"] == ["linkedin"], "the profile's own choice wins"


def test_other_country():
    r = regions.other("Poland")
    assert r.indeed_country == "poland" and "indeed" in r.sites
    assert regions.other("Atlantis").sites == ("linkedin",)


def test_generated_profile_uses_region():
    resume = {"name": "Kim Lee", "title": "Data Analyst",
              "contact": {"location": "Austin, United States", "phone": "+1 555 000 0000"}}
    data = yaml.safe_load(profiles.profile_yaml(resume, "sql"))
    assert data["profile"]["region"] == "US" and "United States" in data["search"]["locations"]
    data = yaml.safe_load(profiles.profile_yaml(resume, "sql", region=regions.other("Poland")))
    assert data["profile"]["region"] == "XX" and data["profile"]["country"] == "Poland"
