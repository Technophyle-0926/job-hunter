# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Reads the built PDF back the way an applicant-tracking system would, and checks nothing got lost."""
from __future__ import annotations

import re
from pathlib import Path

from .schema import normalize


def extract_text(pdf: Path) -> str:
    import pdfplumber

    with pdfplumber.open(str(pdf)) as doc:
        return "\n".join((p.extract_text() or "") for p in doc.pages)


def _n(t: str) -> str:
    return re.sub(r"[^a-z0-9@.+]+", " ", (t or "").lower()).strip()


def check(pdf: Path, resume: dict, max_pages: int = 1) -> list[tuple[bool, str]]:
    """Returns [(passed, message)]."""
    from .render import pdf_pages

    r = normalize(resume)
    raw = extract_text(pdf)
    text = _n(raw)
    res: list[tuple[bool, str]] = []
    pages = pdf_pages(pdf)
    res.append((pages <= max_pages, f"{pages} page(s)" + ("" if pages <= max_pages else f", more than {max_pages}")))
    res.append((len(text) > 300, "Text is selectable (not an image)"))
    bad = re.findall(r"[ﬀ-ﬆ]|\(cid:\d+\)", raw)
    res.append((not bad, "No broken characters (ligatures / unknown glyphs)" if not bad else f"Broken characters found: {set(bad)}"))

    def found(label, value):
        if value:
            res.append((_n(value) in text, f"{label}: {value}"))

    found("Name", r["name"])
    found("Email", r["contact"]["email"])
    phone = re.sub(r"\D", "", r["contact"]["phone"])
    if phone:
        res.append((phone[-10:] in re.sub(r"\D", "", raw), f"Phone: {r['contact']['phone']}"))
    # Headings must appear, in the right order
    T = r["section_titles"]
    heads = [T["summary"] if r["summary"] else None, T["experience"] if r["experience"] else None,
             T["projects"] if r["projects"] else None, T["skills"] if r["skills"] else None,
             (T["education"] if r["certifications"] else T["education"].split(" & ")[0]) if (r["education"] or r["certifications"]) else None]
    last, order_ok = -1, True
    for h in [h for h in heads if h]:
        i = text.find(_n(h))
        res.append((i >= 0, f"Section heading '{h.upper()}' readable"))
        if i >= 0:
            order_ok &= i > last
            last = i
    res.append((order_ok, "Sections read in the right order"))
    for j in r["experience"]:
        found("Company", j["company"])
        found("Role", j["role"])
        found("Dates", j["start"])
    for e in r["education"]:
        found("Education", e["degree"])
    return res
