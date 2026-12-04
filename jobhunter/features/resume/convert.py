# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Any resume (PDF / DOCX / TXT / MD / JSON) → the resume.json format.

Works with no AI (rule-based parser). If an AI tool is available it can tidy the result; every
AI answer is checked against the source (`unsupported`) so nothing gets invented.
The interactive flow (review, save, build) is in interface/menus/resume.py."""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

from jobhunter.features import ai

from . import extract, parse, schema


AI_PROMPT = """You convert a resume into JSON. Below are (1) the resume's text and (2) a draft made by a simple parser.
Return ONE JSON object in exactly this format (same keys as the draft):

{format}

Rules:
- Use ONLY facts in the resume text. Do not invent, embellish, add numbers, companies, dates, links or skills.
- Keep the person's own wording for bullets; you may only fix line-break joins and obvious extraction glitches.
- Dates as "Mon YYYY" (e.g. "Mar 2025") or "Present". Year-only dates stay as the year.
- Under each job, use "bullets" for plain bullet points. Use "projects" only if the resume itself groups
  bullets under project/client names inside that job.
- "skills" is a list of [label, comma-separated items] pairs, grouped as in the resume.
- Leave a field "" or [] when the resume doesn't have it.

(1) RESUME TEXT
-----
{text}
-----

(2) DRAFT
{draft}
"""


def _obj(**props):
    return {"type": "object", "properties": props, "required": list(props)}


STR = {"type": "string"}


STRS = {"type": "array", "items": STR}


JSON_SCHEMA = _obj(
    name=STR, title=STR,
    contact=_obj(phone=STR, email=STR, location=STR, linkedin=STR, github=STR, portfolio=STR),
    summary=STR,
    experience={"type": "array", "items": _obj(
        company=STR, role=STR, location=STR, start=STR, end=STR, bullets=STRS,
        projects={"type": "array", "items": _obj(name=STR, tagline=STR, tags=STRS, bullets=STRS)})},
    projects={"type": "array", "items": _obj(name=STR, link=STR, tags=STRS, description=STR, bullets=STRS)},
    skills={"type": "array", "items": STRS},
    education={"type": "array", "items": _obj(degree=STR, school=STR, year=STR, note=STR)},
    certifications={"type": "array", "items": _obj(name=STR, issuer=STR, year=STR, note=STR)},
    awards=STRS, languages=STRS)


# ------------------------------------------------------------------ AI + verification
def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9%+.#]+", " ", t.lower())


def unsupported(resume: dict, source: str) -> list[tuple[str, str, list[str]]]:
    """Numbers and names in the AI result that don't appear in the source: (where, text, tokens)."""
    src = _norm(source)
    src_compact = src.replace(" ", "")
    out = []

    def check(where, text):
        if not text:
            return
        bad = []
        for tok in re.findall(r"\d[\d.,]*%?\+?", text):
            core = tok.rstrip(".,")
            if core and core.replace(",", "") not in src_compact and core not in src:
                bad.append(core)
        for tok in re.findall(r"\b[A-Z][A-Za-z0-9.&+-]{2,}\b", text):
            if _norm(tok).strip() not in src:
                bad.append(tok)
        if bad:
            out.append((where, text, sorted(set(bad))))

    r = schema.normalize(resume)
    check("Summary", r["summary"])
    for j in r["experience"]:
        for f in ("company", "role"):
            check(f"Experience · {f}", j[f])
        check("Experience · start", " ".join(re.findall(r"\d{4}", j["start"])))  # month names get normalised
        for b in j["bullets"]:
            check(f"{j['company']} bullet", b)
        for p in j["projects"]:
            check(f"{j['company']} · project", p["name"])
            for b in p["bullets"]:
                check(f"{j['company']} · {p['name']}", b)
    for p in r["projects"]:
        check("Project", f"{p['name']} {p['description']}")
        for b in p["bullets"]:
            check(f"Project · {p['name']}", b)
    for e in r["education"]:
        check("Education", f"{e['degree']} {e['school']} {e['year']}")
    return out


def drop_unsupported(resume: dict, flags) -> dict:
    """Removes bullets that contain unsupported tokens (used with --yes)."""
    bad = {t for _, t, _ in flags}
    r = copy.deepcopy(resume)
    for j in r.get("experience", []):
        j["bullets"] = [b for b in j.get("bullets", []) if b not in bad]
        for p in j.get("projects", []):
            p["bullets"] = [b for b in p.get("bullets", []) if b not in bad]
    for p in r.get("projects", []):
        p["bullets"] = [b for b in p.get("bullets", []) if b not in bad]
    if r.get("summary") in bad:
        r["summary"] = ""
    return r


def ai_improve(draft: dict, source: str, cfg: dict, workdir: Path) -> dict | None:
    fmt = schema.__doc__.split("\n\n", 1)[1].rsplit('"""', 1)[0].strip()
    prompt = AI_PROMPT.format(format=fmt, text=source[:20000], draft=json.dumps(draft, indent=1, ensure_ascii=False))
    out = ai.parse_json(ai.ask(prompt, cfg, workdir, label="Tidying the resume with AI", schema=JSON_SCHEMA))
    if not isinstance(out, dict) or not out.get("name"):
        return None  # no AI, it failed, or the answer wasn't a usable resume
    return out


# ------------------------------------------------------------------ main entry
def load_any(src: Path) -> tuple[dict, str, list[str]]:
    """(resume, source text, notes) from any supported file."""
    if src.suffix.lower() == ".json":
        data = json.loads(src.read_text(encoding="utf-8"))
        return schema.normalize(data), json.dumps(data), []
    lines = extract.extract(src)
    resume, notes = parse.parse(lines)
    return resume, extract.plain_text(lines), notes
