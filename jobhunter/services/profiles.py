# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Profile management: one folder per person (see core/storage.py for the layout).

Create (from a resume, blank, copy, import), read (list, stats), update (rename, tag), delete,
export/import as zip. No prompts here: errors are raised as ProfileError for the interface to show.
"""
from __future__ import annotations

import json
import re
import shutil
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import yaml

from jobhunter.core import config, files, regions, storage
from jobhunter.features.resume.parse import COUNTRIES, ym
from jobhunter.features.resume.schema import normalize
from jobhunter.services import backup

EXPORT_FORMAT = 1
MANIFEST = "jobhunter-export.json"
GENERIC_TITLE_WORDS = {"developer", "engineer", "senior", "junior", "sr", "jr", "software", "lead", "associate", "intern",
                       "trainee", "specialist", "consultant", "and", "the", "of", "i", "ii", "iii", "manager", "executive",
                       "professional", "expert", "freelance", "freelancer", "&", "-", "/", "application", "app"}


class ProfileError(Exception):
    pass


# ------------------------------------------------------------------ settings generated from a resume
def skill_items(resume: dict) -> list[str]:
    items: list[str] = []
    for _, value in normalize(resume)["skills"]:
        for part in re.split(r"[,·;|]", re.sub(r"\([^)]*\)", "", value)):
            part = part.strip(" .")
            if 1 < len(part) <= 25 and part.lower() not in (i.lower() for i in items):
                items.append(part)
    return items


def primary_candidates(resume: dict) -> list[str]:
    r = normalize(resume)
    words = [w for w in re.split(r"[\s/,()|-]+", r["title"].lower()) if w and w not in GENERIC_TITLE_WORDS and len(w) > 1]
    cands = list(dict.fromkeys(words))
    for s in skill_items(resume)[:12]:
        if s.lower() not in cands:
            cands.append(s.lower())
    return cands[:12]


def experience_start(resume: dict) -> str:
    starts = [ym(j["start"]) for j in normalize(resume)["experience"] if ym(j["start"])]
    return min(starts) if starts else ""


def split_location(loc: str) -> tuple[str, str]:
    parts = [p.strip() for p in (loc or "").split(",") if p.strip()]
    if not parts:
        return "", ""
    country = parts[-1] if parts[-1].lower() in COUNTRIES else ""
    city = parts[0] if parts[0] != country else ""
    return city, country


def profile_yaml(resume: dict, primary: str, extra: dict | None = None,
                 region: "str | regions.Region | None" = None) -> str:
    """A commented profile.yaml built from the resume. Everything can be edited later.
    region: a code from core.regions (default: guessed from the phone number and location)."""
    r = normalize(resume)
    extra = extra or {}
    current = next((j for j in r["experience"] if j["end"].lower() == "present"),
                   r["experience"][0] if r["experience"] else {})
    city, country = split_location(r["contact"]["location"])
    reg = region if isinstance(region, regions.Region) else \
        regions.get(region or regions.guess(r["contact"]["location"], r["contact"]["phone"]))
    title = r["title"] or current.get("role", "") or "Developer"
    tl = title.lower()
    role_words = [w for w in re.split(r"[\s/,()|-]+", tl) if w in ("developer", "engineer", "analyst", "designer",
                                                                     "scientist", "manager", "consultant", "tester",
                                                                     "architect")]
    skills = skill_items(resume)
    edu = r["education"][0] if r["education"] else {}
    data = {
        "meta": {"tag": extra.get("tag", "")},
        "profile": {
            "region": reg.code,
            **({"country": reg.name} if reg.code not in regions.REGIONS else {}),
            "experience_start": experience_start(resume),
            "current_company": current.get("company", ""),
            "current_title": current.get("role", "") or title,
            "notice_period_days": extra.get("notice_period_days", 30),
            "current_ctc_lpa": extra.get("current_ctc_lpa"),
            "expected_ctc_lpa": extra.get("expected_ctc_lpa"),
            "willing_to_relocate": extra.get("willing_to_relocate", False),
            "highest_education": ", ".join(x for x in (edu.get("degree"), edu.get("school")) if x)
                                 + (f" ({edu['year']})" if edu.get("year") else ""),
            "work_authorization": extra.get("work_authorization", ""),
        },
        "targets": {
            "primary": [primary] if primary else [],
            "related_titles": [], "weak_titles": [], "avoid_titles": [],
            "domain_words": [primary] if primary else [],
            "alt_title": "",
            "home_label": city or "home city",
        },
        "search": {
            "queries": list(dict.fromkeys([tl] + ([f"{primary} {role_words[0]}"] if primary and role_words else []))),
            "locations": [x for x in (city, reg.name) if x],
            "remote_locations": [reg.name, "Worldwide"],
        },
        "filters": {
            "title_must_match_any": list(dict.fromkeys(([primary] if primary else []) + role_words + [tl])),
            "home_cities": [city.lower()] if city else [],
            "relocate_cities": [],
        },
        "skill_keywords": [s.lower() for s in skills[:40]],
        "freelance": {
            "queries": list(dict.fromkeys([x for x in (primary, tl) if x])),
            "search_term": primary or tl,
            "remotive_queries": [primary or tl],
            "primary": [primary] if primary else [],
            "secondary": [s.lower() for s in skills if s.lower() != primary][:6],
            "gate_words": list(dict.fromkeys(([primary] if primary else []) + [s.lower() for s in skills[:8]] + role_words)),
            "hourly_rate_usd": extra.get("hourly_rate_usd", 12),
            "weekend_hours": extra.get("weekend_hours", 16),
        },
    }
    head = (f"# Personal settings for {r['name']}. These override config.yaml.\n"
            "# Generated from the resume: check the targets, queries and skill keywords, then run `jh jobs rescore`.\n"
            f"# Country: {reg.name} (change it in Settings). Salary values (*_ctc_lpa) are in {reg.salary_hint}.\n\n")
    return head + yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=110)


# ------------------------------------------------------------------ create
def check_new_name(name: str) -> str:
    slug = storage.slugify(name, 30)
    if storage.Profile(slug).dir.exists():
        raise ProfileError(f"A profile called '{slug}' already exists.")
    return slug


def unique_name(base: str) -> str:
    name, n = storage.slugify(base, 30), 2
    while storage.Profile(name).dir.exists():
        name = f"{storage.slugify(base, 27)}-{n}"
        n += 1
    return name


def save(name: str, resume: dict, settings_text: str | None = None) -> storage.Profile:
    prof = storage.Profile(name)
    prof.dir.mkdir(parents=True, exist_ok=True)
    prof.resume.write_text(json.dumps(resume, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if settings_text is not None:
        prof.settings.write_text(settings_text, encoding="utf-8")
    return prof


def create_blank(name: str, person: dict, primary: str = "") -> storage.Profile:
    """person: name, title, email, phone, location. The rest of the resume is filled in later."""
    slug = check_new_name(name)
    resume = normalize({"name": person.get("name", ""), "title": person.get("title", ""),
                        "contact": {k: person.get(k, "") for k in ("email", "phone", "location")}})
    primary = primary or (primary_candidates(resume) or [""])[0]
    return save(slug, resume, profile_yaml(resume, primary))


def copy(src: str, dst: str, history: bool = False, logins: bool = False) -> storage.Profile:
    """Duplicates a profile, e.g. the same person targeting different roles."""
    s = _existing(src)
    slug = check_new_name(dst)
    d = storage.Profile(slug)
    d.dir.mkdir(parents=True)
    for f in (s.resume, s.settings, s.notes):
        if f.exists():
            shutil.copy2(f, d.dir / f.name)
    if history and s.db.exists():
        shutil.copy2(s.db, d.db)
    if logins and s.browser.exists():
        files.copy(s.browser, d.browser)
    set_tag(slug, f"copy of {src}")
    return d


# ------------------------------------------------------------------ read
@dataclass
class ProfileInfo:
    name: str
    person: str
    title: str
    tag: str
    jobs: int
    applied: int
    gigs: int
    size: int
    last_used: datetime | None
    active: bool


def _existing(name: str) -> storage.Profile:
    p = storage.Profile(name)
    if not p.dir.exists():
        known = ", ".join(storage.list_profiles()) or "none"
        raise ProfileError(f"No profile called '{name}'. Profiles: {known}.")
    return p


def describe(name: str) -> str:
    try:
        r = normalize(json.loads(storage.Profile(name).resume.read_text(encoding="utf-8")))
        return f"{r['name']} · {r['title']}".strip(" ·")
    except Exception:
        return "(no resume yet)"


def get_tag(name: str) -> str:
    try:
        data = yaml.safe_load(storage.Profile(name).settings.read_text(encoding="utf-8")) or {}
        return str((data.get("meta") or {}).get("tag") or "")
    except Exception:
        return ""


def info(name: str) -> ProfileInfo:
    import sqlite3

    p = _existing(name)
    jobs = applied = gigs = 0
    if p.db.exists():
        try:
            con = sqlite3.connect(p.db)
            jobs = con.execute("SELECT COUNT(*) FROM jobs WHERE status != 'filtered'").fetchone()[0]
            applied = con.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('applied','interview','offer')").fetchone()[0]
            gigs = con.execute("SELECT COUNT(*) FROM gigs WHERE status != 'filtered'").fetchone()[0]
            con.close()
        except sqlite3.Error:
            pass
    stamps = [f.stat().st_mtime for f in (p.db, p.resume, p.settings) if f.exists()]
    person = describe(name)
    who, _, title = person.partition(" · ")
    return ProfileInfo(name=name, person=who, title=title, tag=get_tag(name), jobs=jobs, applied=applied, gigs=gigs,
                       size=files.size_of(p.dir), last_used=datetime.fromtimestamp(max(stamps)) if stamps else None,
                       active=storage.active_name() == name)


def all_info() -> list[ProfileInfo]:
    return [info(n) for n in storage.list_profiles()]


# ------------------------------------------------------------------ update
def set_tag(name: str, tag: str) -> None:
    config.save_profile_values(_existing(name), {"meta": {"tag": tag.strip()}})


def rename(old: str, new: str) -> storage.Profile:
    src = _existing(old)
    slug = check_new_name(new)
    backup.backup_profile(old, "rename")
    dst = storage.Profile(slug)
    src.dir.rename(dst.dir)
    if storage.saved_active() == old:
        storage.set_active(slug)
    return dst


def use(name: str) -> None:
    _existing(name)
    storage.set_active(name)


# ------------------------------------------------------------------ delete
def delete(name: str, make_backup: bool = True) -> Path | None:
    """Deletes the profile folder. Returns the backup zip (if one was made)."""
    p = _existing(name)
    zip_path = backup.backup_profile(name, "delete") if make_backup else None
    files.remove(p.dir)
    if storage.saved_active() == name:
        rest = storage.list_profiles()
        storage.set_active(rest[0] if len(rest) == 1 else None)
    return zip_path


# ------------------------------------------------------------------ export / import
def export(name: str, dest_dir: Path, history: bool = True, logins: bool = False) -> Path:
    p = _existing(name)
    stamp = datetime.now().strftime("%Y%m%d")
    out = Path(dest_dir) / f"{name}-profile-{stamp}.zip"
    skip = ["__pycache__", ".DS_Store"] + ([] if logins else ["browser-profile"]) + ([] if history else ["jobs.db", "out"])
    tmp = Path(tempfile.mkdtemp())
    manifest = tmp / MANIFEST
    manifest.write_text(json.dumps({"format": EXPORT_FORMAT, "kind": "profile", "name": name,
                                    "created": datetime.now().isoformat(timespec="seconds"),
                                    "history": history, "logins": logins}, indent=2), encoding="utf-8")
    files.zip_paths([(manifest, MANIFEST), (p.dir, "profile")], out, skip_names=tuple(skip))
    files.remove(tmp)
    return out


def read_manifest(zip_path: Path) -> dict:
    import zipfile
    try:
        with zipfile.ZipFile(zip_path) as z:
            return json.loads(z.read(MANIFEST))
    except (KeyError, zipfile.BadZipFile, json.JSONDecodeError) as e:
        raise ProfileError(f"{Path(zip_path).name} isn't a Job Hunter export ({e}).")


def import_zip(zip_path: Path, name: str = "") -> storage.Profile:
    m = read_manifest(zip_path)
    if m.get("kind") != "profile":
        raise ProfileError("This is a share pack, not a profile export. Use `jh share import` for it.")
    slug = check_new_name(name or m.get("name") or "imported")
    tmp = Path(tempfile.mkdtemp())
    try:
        files.safe_extract(zip_path, tmp)
        if not (tmp / "profile").exists():
            raise ProfileError("The archive has no profile folder.")
        shutil.move(str(tmp / "profile"), storage.Profile(slug).dir)
    finally:
        files.remove(tmp)
    return storage.Profile(slug)


def import_v1(folder: Path, name: str = "") -> storage.Profile:
    """Copies a v1 job-hunter folder (resume/resume.json, config.yaml profile, data/jobs.db) into a profile."""
    folder = Path(folder).expanduser()
    src = folder / "resume" / "resume.json"
    if not src.exists():
        raise ProfileError(f"{src} not found. Point at the v1 job-hunter folder.")
    resume = json.loads(src.read_text(encoding="utf-8"))
    if "open_source" in resume and "projects" not in resume:
        resume["projects"] = resume.pop("open_source")
    slug = check_new_name(name) if name else unique_name((resume.get("name") or "me").split()[0])
    old = yaml.safe_load((folder / "config.yaml").read_text(encoding="utf-8")) if (folder / "config.yaml").exists() else {}
    data = yaml.safe_load(profile_yaml(resume, (primary_candidates(resume) or [""])[0]))
    data["profile"].update({k: v for k, v in (old.get("profile") or {}).items()
                            if k not in ("resume_filename", "cover_letter_filename")})
    for k in ("search", "filters", "freelance"):
        for kk in ("queries", "locations", "remote_locations", "title_must_match_any", "home_cities", "relocate_cities",
                   "hourly_rate_usd", "weekend_hours"):
            if kk in (old.get(k) or {}):
                data[k][kk] = old[k][kk]
    if old.get("skill_keywords"):
        data["skill_keywords"] = old["skill_keywords"]
    prof = save(slug, resume, f"# Imported from {folder}\n" + yaml.safe_dump(data, sort_keys=False, allow_unicode=True,
                                                                               width=110))
    if (folder / "data" / "jobs.db").exists():
        shutil.copy2(folder / "data" / "jobs.db", prof.db)
    if (folder / "data" / "browser-profile").exists():
        files.copy(folder / "data" / "browser-profile", prof.browser)
    return prof
