# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
import json

import pytest

from jobhunter.services import profiles
from jobhunter.features.resume import ats, convert, extract, parse, render, schema

from .conftest import FIX


@pytest.fixture(scope="module")
def priya():
    r, notes = parse.parse(extract.extract(FIX / "priya_sharma.docx"))
    return r


@pytest.fixture(scope="module")
def alex():
    r, notes = parse.parse(extract.extract(FIX / "alex_kim.txt"))
    return r


def test_docx_header(priya):
    assert priya["name"] == "Priya Sharma"
    assert priya["title"] == "Backend Developer"
    assert priya["contact"]["email"] == "priya.sharma.dev@example.com"
    assert priya["contact"]["location"] == "Pune, India"


def test_docx_experience(priya):
    jobs = priya["experience"]
    assert [j["company"] for j in jobs] == ["ShopKart Technologies Pvt Ltd", "Logix Solutions"]
    assert jobs[0]["role"] == "Software Engineer"
    assert (jobs[0]["start"], jobs[0]["end"]) == ("Jun 2023", "Present")
    assert (jobs[1]["start"], jobs[1]["end"]) == ("Jul 2021", "May 2023")
    assert len(jobs[0]["bullets"]) == 3 and len(jobs[1]["bullets"]) == 2


def test_docx_other_sections(priya):
    assert [p["name"] for p in priya["projects"]] == ["RateLimiter", "ExpenseBot"]
    assert priya["projects"][0]["link"] == "github.com/priyasharma/ratelimiter"
    assert ["Languages", "Python, Go, SQL"] in [list(x) for x in priya["skills"]]
    assert priya["education"][0]["year"] == "2021"
    assert priya["certifications"][0]["issuer"] == "Amazon Web Services"


def test_txt(alex):
    assert alex["name"] == "Alex Kim"
    assert [j["role"] for j in alex["experience"]] == ["Data Analyst", "Business Analyst Intern"]
    assert alex["experience"][0]["location"] == "San Francisco"
    assert alex["education"][0]["school"] == "University of California, Davis"
    assert alex["languages"] == ["English", "Korean"]


def test_inline_heading_inside_skills_is_a_row():
    lines = [extract.Line(text=t) for t in ["Jane Doe", "jane@example.com", "SKILLS", "Languages: Python, Go",
                                             "Tools: Docker"]]
    r, _ = parse.parse(lines)
    assert [list(x) for x in r["skills"]] == [["Languages", "Python, Go"], ["Tools", "Docker"]]
    assert r["languages"] == []


def test_dates():
    assert parse.norm_date("June 2023") == "Jun 2023"
    assert parse.norm_date("07/2021") == "Jul 2021"
    assert parse.norm_date("current") == "Present"
    assert parse.ym("Mar 2025") == "2025-03"


def test_schema_maps_old_keys():
    r = schema.normalize({"name": "A", "open_source": [{"name": "X"}], "skills": {"Lang": "Dart"}})
    assert r["projects"][0]["name"] == "X"
    assert r["skills"] == [["Lang", "Dart"]]


def test_fact_check_flags_invented_numbers(alex):
    src = (FIX / "alex_kim.txt").read_text()
    assert convert.unsupported(alex, src) == []
    fake = json.loads(json.dumps(alex))
    fake["experience"][0]["bullets"].append("Grew revenue by 37% at Google")
    flags = convert.unsupported(fake, src)
    assert flags and {"37%", "Google"} <= set(flags[0][2])
    assert "Grew revenue by 37% at Google" not in convert.drop_unsupported(fake, flags)["experience"][0]["bullets"]


def test_profile_yaml_is_valid(alex):
    import yaml
    from jobhunter.core import config, storage
    text = profiles.profile_yaml(alex, "data")
    profiles.save("alex", alex, text)
    cfg = config.load(storage.Profile("alex"))
    assert cfg["targets"]["primary"] == ["data"]
    assert cfg["profile"]["experience_start"] == "2021-05"
    assert yaml.safe_load(text)["search"]["locations"][0] == "San Francisco"


@pytest.mark.slow
def test_render_one_page_and_ats(priya, tmp_path):
    pdf = tmp_path / "p.pdf"
    _, pages, _ = render.build(priya, pdf)
    assert pages == 1 and pdf.with_suffix(".html").exists()
    results = ats.check(pdf, priya)
    assert all(ok for ok, _ in results), [m for ok, m in results if not ok]


@pytest.mark.slow
def test_round_trip(priya, tmp_path):
    """Our own PDF parses back to the same facts."""
    pdf = tmp_path / "p.pdf"
    render.build(priya, pdf)
    back, _ = parse.parse(extract.extract(pdf))
    assert back["name"] == priya["name"]
    assert [j["company"] for j in back["experience"]] == [j["company"] for j in priya["experience"]]
    assert sum(len(j["bullets"]) for j in back["experience"]) == sum(len(j["bullets"]) for j in priya["experience"])
    assert [p["name"] for p in back["projects"]] == [p["name"] for p in priya["projects"]]


@pytest.mark.slow
def test_fixture_resume_one_page(tmp_path):
    r = json.loads((FIX / "profiles" / "sam" / "resume.json").read_text())
    pdf = tmp_path / "s.pdf"
    _, pages, _ = render.build(r, pdf)
    assert pages == 1
    assert all(ok for ok, _ in ats.check(pdf, r))
