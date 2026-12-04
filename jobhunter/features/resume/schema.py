# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""The resume.json format. Older files (experience → projects, `open_source`) keep working unchanged.

{
  "name": "", "title": "",
  "contact": {"phone": "", "email": "", "location": "", "linkedin": "", "github": "", "portfolio": ""},
  "summary": "",
  "experience": [{"company": "", "role": "", "location": "", "start": "Mar 2025", "end": "Present",
                  "bullets": ["..."],                                   # bullets directly under the job, and/or
                  "projects": [{"name": "", "tagline": "", "tags": [], "bullets": []}]}],
  "projects":   [{"name": "", "link": "", "tags": [], "description": "", "bullets": []}],
  "skills":     [["Languages", "Dart, Kotlin"], ...],
  "education":  [{"degree": "", "school": "", "year": "", "note": ""}],
  "certifications": [{"name": "", "issuer": "", "year": "", "note": ""}],
  "awards": [""], "languages": [""],
  "section_titles": {"projects": "Projects"}                           # optional heading overrides
}
"""
from __future__ import annotations

import copy
import re

CONTACT_KEYS = ("location", "phone", "email", "linkedin", "github", "portfolio")
DEFAULT_TITLES = {"summary": "Summary", "experience": "Experience", "projects": "Projects", "skills": "Skills",
                  "education": "Education & Certification", "additional": "Additional"}


def s(v) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip()


def _list(v):
    return [x for x in (v or []) if x not in (None, "", [], {})]


def normalize(r: dict) -> dict:
    """Fills defaults so the renderer and the rest of the tool can rely on every key existing."""
    r = copy.deepcopy(r or {})
    out = {"name": s(r.get("name")), "title": s(r.get("title")), "summary": s(r.get("summary"))}
    c = r.get("contact") or {}
    out["contact"] = {k: s(c.get(k)) for k in CONTACT_KEYS}
    out["experience"] = []
    for j in _list(r.get("experience")):
        projects = [{"name": s(p.get("name")), "tagline": s(p.get("tagline")),
                     "tags": [s(t) for t in _list(p.get("tags"))],
                     "bullets": [s(b) for b in _list(p.get("bullets"))]} for p in _list(j.get("projects"))]
        out["experience"].append({
            "company": s(j.get("company")), "role": s(j.get("role")), "location": s(j.get("location")),
            "start": s(j.get("start")), "end": s(j.get("end")),
            "bullets": [s(b) for b in _list(j.get("bullets"))], "projects": projects})
    projects = _list(r.get("projects")) or _list(r.get("open_source"))
    out["projects"] = [{"name": s(p.get("name")), "link": s(p.get("link")),
                        "tags": [s(t) for t in _list(p.get("tags"))], "description": s(p.get("description")),
                        "bullets": [s(b) for b in _list(p.get("bullets"))]}
                       for p in projects]
    skills = r.get("skills") or []
    if isinstance(skills, dict):
        skills = list(skills.items())
    rows = []
    for row in skills:
        if isinstance(row, (list, tuple)) and len(row) >= 2:
            rows.append([s(row[0]), s(row[1] if not isinstance(row[1], list) else ", ".join(row[1]))])
        elif isinstance(row, str) and s(row):
            rows.append(["", s(row)])
    flat = [v for k, v in rows if not k]
    out["skills"] = [r_ for r_ in rows if r_[0]] + ([["Skills", ", ".join(flat)]] if flat else [])
    out["education"] = [{k: s(e.get(k)) for k in ("degree", "school", "year", "note")} for e in _list(r.get("education"))]
    out["certifications"] = [{k: s(x.get(k)) for k in ("name", "issuer", "year", "note")}
                             for x in _list(r.get("certifications"))]
    out["awards"] = [s(a) for a in _list(r.get("awards"))]
    out["languages"] = [s(a) for a in _list(r.get("languages"))]
    out["section_titles"] = {**DEFAULT_TITLES, **{k: s(v) for k, v in (r.get("section_titles") or {}).items() if s(v)}}
    return out


EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.I)


def problems(r: dict) -> tuple[list[str], list[str]]:
    """(errors that block building, warnings worth fixing)."""
    r = normalize(r)
    errors, warns = [], []
    if not r["name"]:
        errors.append("Name is missing.")
    if not r["contact"]["email"]:
        errors.append("Email is missing.")
    elif not EMAIL.match(r["contact"]["email"]):
        warns.append(f"Email looks wrong: {r['contact']['email']}")
    if not r["contact"]["phone"]:
        warns.append("Phone number is missing.")
    if not r["title"]:
        warns.append("Job title under your name is missing (e.g. 'Flutter Developer').")
    if not r["summary"]:
        warns.append("Summary is empty.")
    if not r["experience"] and not r["projects"]:
        warns.append("No experience or projects found.")
    for j in r["experience"]:
        label = f"{j['role'] or '?'} at {j['company'] or '?'}"
        if not j["company"] or not j["role"]:
            warns.append(f"Experience '{label}' is missing the company or role.")
        if not j["start"]:
            warns.append(f"Experience '{label}' has no start date.")
        if not j["bullets"] and not any(p["bullets"] for p in j["projects"]):
            warns.append(f"Experience '{label}' has no bullet points.")
    if not r["skills"]:
        warns.append("No skills listed.")
    if not r["education"]:
        warns.append("No education listed.")
    return errors, warns


def all_bullets(r: dict):
    """Yields (label, list, index) for every bullet, so they can be shown and trimmed."""
    for p in r.get("projects", []):
        for i, b in enumerate(p.get("bullets", [])):
            yield f"Project · {p.get('name')}", p["bullets"], i
    for j in r.get("experience", []):
        for i, b in enumerate(j.get("bullets", [])):
            yield f"{j.get('company')}", j["bullets"], i
        for p in j.get("projects", []):
            for i, b in enumerate(p.get("bullets", [])):
                yield f"{j.get('company')} · {p.get('name')}", p["bullets"], i
