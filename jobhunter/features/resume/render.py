# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Renders resume.json into the fixed one-page A4 template (HTML + PDF via Chromium)."""
from __future__ import annotations

import html
import re
from datetime import date
from pathlib import Path

from .schema import normalize

# Spacing levels tried in order until the resume fits. Level 0 is the original layout.
LEVELS = [
    dict(font=9.3, lh=1.30, mv=10, mh=12, h2=8, proj=5),
    dict(font=9.2, lh=1.27, mv=9, mh=11, h2=7, proj=4),
    dict(font=9.0, lh=1.25, mv=8, mh=11, h2=6, proj=4),
    dict(font=8.8, lh=1.22, mv=8, mh=10, h2=5, proj=3),
]


def css(lv: dict) -> str:
    return f"""
@page {{ size: A4; margin: {lv['mv']}mm {lv['mh']}mm; }}
* {{ box-sizing: border-box; }}
body {{ font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; font-size: {lv['font']}pt; line-height: {lv['lh']};
       color: #1b1b1b; margin: 0; font-variant-ligatures: none; font-feature-settings: "liga" 0, "clig" 0; }}
h1 {{ font-size: 20pt; letter-spacing: .5px; margin: 0; font-weight: 700; }}
.title {{ font-size: 10.5pt; color: #2457a6; font-weight: 600; margin-top: 1px; }}
.contact {{ margin-top: 4px; color: #333; font-size: 8.8pt; }}
.contact span + span::before {{ content: "  |  "; color: #999; }}
a {{ color: inherit; text-decoration: none; }}
h2 {{ font-size: 10pt; text-transform: uppercase; letter-spacing: 1.2px; color: #2457a6;
     border-bottom: 1px solid #c9d3e3; padding-bottom: 2px; margin: {lv['h2']}px 0 4px; }}
.row {{ display: flex; justify-content: space-between; align-items: baseline; gap: 12px; }}
.company {{ font-weight: 700; font-size: 10pt; }}
.muted {{ color: #555; white-space: nowrap; }}
.job + .job {{ margin-top: {lv['proj'] + 2}px; }}
.proj {{ margin: {lv['proj']}px 0 0; break-inside: avoid; }}
.proj-name {{ font-weight: 700; }}
.proj-tag {{ color: #555; font-style: italic; }}
ul {{ margin: 2px 0 0; padding-left: 15px; }}
li {{ margin: 1px 0; }}
.sk {{ margin: 1px 0; }}
p {{ margin: 0; }}
"""


def esc(v) -> str:
    return html.escape(str(v or ""), quote=True)


def link(text: str) -> str:
    shown = re.sub(r"^https?://(www\.)?", "", text).rstrip("/")
    href = text if re.match(r"^https?://", text) else f"https://{text}"
    return f'<a href="{esc(href)}">{esc(shown)}</a>'


def contact_line(c: dict) -> str:
    parts = []
    if c.get("location"):
        parts.append(esc(c["location"]))
    if c.get("phone"):
        parts.append(esc(c["phone"]))
    if c.get("email"):
        parts.append(f'<a href="mailto:{esc(c["email"])}">{esc(c["email"])}</a>')
    for k in ("linkedin", "github", "portfolio"):
        if c.get(k):
            parts.append(link(c[k]))
    return "".join(f"<span>{p}</span>" for p in parts)


def _bullets(items) -> str:
    return f"<ul>{''.join(f'<li>{esc(b)}</li>' for b in items)}</ul>" if items else ""


def _dates(j) -> str:
    if j["start"] and j["end"]:
        return f"{esc(j['start'])} to {esc(j['end'])}"
    return esc(j["start"] or j["end"])


def render_html(resume: dict, level: int = 0) -> str:
    r = normalize(resume)
    T = r["section_titles"]
    lv = LEVELS[max(0, min(level, len(LEVELS) - 1))]
    out = [f'<h1>{esc(r["name"])}</h1>']
    if r["title"]:
        out.append(f'<div class="title">{esc(r["title"])}</div>')
    out.append(f'<div class="contact">{contact_line(r["contact"])}</div>')
    if r["summary"]:
        out.append(f'<h2>{esc(T["summary"])}</h2><p>{esc(r["summary"])}</p>')
    if r["experience"]:
        jobs = []
        for j in r["experience"]:
            head = ", ".join(esc(x) for x in (j["role"], j["company"]) if x)
            right = " · ".join(x for x in (esc(j["location"]), _dates(j)) if x)
            body = _bullets(j["bullets"]) + "".join(
                f'<div class="proj"><span class="proj-name">{esc(p["name"])}</span>'
                + (f' <span class="proj-tag">| {esc(p["tagline"])}</span>' if p["tagline"] else "")
                + _bullets(p["bullets"]) + "</div>" for p in j["projects"])
            jobs.append(f'<div class="job"><div class="row"><span class="company">{head}</span>'
                        f'<span class="muted">{right}</span></div>{body}</div>')
        out.append(f'<h2>{esc(T["experience"])}</h2>' + "".join(jobs))
    if r["projects"]:
        items = "".join(
            f'<li><b>{esc(p["name"])}</b>' + (f' ({link(p["link"])})' if p["link"] else "")
            + (f': {esc(p["description"])}' if p["description"] else "") + _bullets(p["bullets"]) + "</li>"
            for p in r["projects"])
        out.append(f'<h2>{esc(T["projects"])}</h2><ul>{items}</ul>')
    if r["skills"]:
        out.append(f'<h2>{esc(T["skills"])}</h2>' + "".join(
            f'<p class="sk"><b>{esc(k)}:</b> {esc(v)}</p>' for k, v in r["skills"]))
    edu = [f'<b>{esc(e["degree"])}</b>' + "".join(f", {esc(x)}" for x in (e["school"], e["note"]) if x)
           + (f' ({esc(e["year"])})' if e["year"] else "") for e in r["education"]]
    edu += [f'<b>{esc(x["name"])}</b>' + "".join(f", {esc(y)}" for y in (x["issuer"], x["note"]) if y)
            + (f' ({esc(x["year"])})' if x["year"] else "") for x in r["certifications"]]
    if edu:
        heading = T["education"] if r["certifications"] else T["education"].split(" & ")[0]
        out.append(f'<h2>{esc(heading)}</h2><p>{" &nbsp;·&nbsp; ".join(edu)}</p>')
    extra = []
    if r["awards"]:
        extra.append(f'<p class="sk"><b>Awards:</b> {esc("; ".join(r["awards"]))}</p>')
    if r["languages"]:
        extra.append(f'<p class="sk"><b>Languages:</b> {esc(", ".join(r["languages"]))}</p>')
    if extra:
        out.append(f'<h2>{esc(T["additional"])}</h2>' + "".join(extra))
    return (f'<!doctype html><html><head><meta charset="utf-8"><title>{esc(r["name"])} - Resume</title>'
            f'<style>{css(lv)}</style></head><body>\n' + "\n".join(out) + "\n</body></html>")


def pdf_pages(path: Path) -> int:
    return len(re.findall(rb"/Type\s*/Page[^s]", Path(path).read_bytes()))


class Renderer:
    """Keeps one headless Chromium open while trying several layouts."""

    def __enter__(self):
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        try:
            self.browser = self._pw.chromium.launch()
        except Exception as e:
            self._pw.stop()
            raise RuntimeError("Chromium for PDF export isn't installed. Run `jh doctor` (or "
                               "`python -m playwright install chromium`).") from e
        return self

    def pdf(self, html_doc: str, pdf_path: Path) -> Path:
        pdf_path = Path(pdf_path)
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        pdf_path.with_suffix(".html").write_text(html_doc, encoding="utf-8")
        page = self.browser.new_page()
        page.set_content(html_doc, wait_until="load")
        page.pdf(path=str(pdf_path), format="A4", prefer_css_page_size=True, print_background=True)
        page.close()
        return pdf_path

    def __exit__(self, *a):
        self.browser.close()
        self._pw.stop()


def build(resume: dict, pdf_path: Path, max_pages: int = 1, autofit: bool = True) -> tuple[Path, int, int]:
    """Builds HTML + PDF. Tightens spacing step by step until it fits max_pages.
    Returns (pdf path, page count, spacing level used)."""
    with Renderer() as rd:
        levels = range(len(LEVELS)) if autofit else [0]
        for lv in levels:
            rd.pdf(render_html(resume, lv), pdf_path)
            n = pdf_pages(pdf_path)
            if n <= max_pages:
                return Path(pdf_path), n, lv
        return Path(pdf_path), n, lv


# ------------------------------------------------------------------ cover letter
COVER_CSS = """
@page { size: A4; margin: 16mm 18mm; }
* { box-sizing: border-box; }
body { font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; font-size: 10pt; line-height: 1.45;
       color: #1b1b1b; margin: 0; font-variant-ligatures: none; }
h1 { font-size: 20pt; letter-spacing: .5px; margin: 0; font-weight: 700; }
.title { font-size: 10.5pt; color: #2457a6; font-weight: 600; margin-top: 1px; }
.contact { margin-top: 4px; color: #333; font-size: 8.8pt; }
.contact span + span::before { content: "  |  "; color: #999; }
a { color: inherit; text-decoration: none; }
.divider { border: none; border-top: 1px solid #c9d3e3; margin: 12px 0 16px; }
.meta { margin-bottom: 16px; font-size: 9.5pt; color: #333; line-height: 1.4; }
.meta .date { margin-bottom: 10px; color: #666; }
.meta .recipient { font-weight: 600; color: #1b1b1b; }
.subject { font-size: 10.5pt; font-weight: 700; color: #2457a6; margin: 14px 0 14px; }
.body p { margin: 0 0 12px; }
"""


def render_cover_letter_html(resume: dict, job: dict, cover_text: str) -> str:
    r = normalize(resume)
    company, role, loc = esc(job.get("company") or "Hiring Team"), esc(job.get("title") or r["title"]), esc(job.get("location") or "")
    paras = "".join(f"<p>{esc(p).replace(chr(10), '<br>')}</p>"
                    for p in (cover_text or "").strip().split("\n\n") if p.strip())
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>{esc(r['name'])} - Cover Letter</title>
<style>{COVER_CSS}</style></head><body>
<h1>{esc(r['name'])}</h1><div class="title">{esc(r['title'])}</div><div class="contact">{contact_line(r['contact'])}</div>
<div class="divider"></div>
<div class="meta"><div class="date">{date.today():%B %d, %Y}</div>
<div class="recipient">Hiring Team<br>{company}{f'<br>{loc}' if loc else ''}</div></div>
<div class="subject">Application for {role}</div><div class="body">{paras}</div></body></html>"""


def build_cover_letter(resume: dict, job: dict, cover_text: str, pdf_path: Path) -> Path:
    with Renderer() as rd:
        return rd.pdf(render_cover_letter_html(resume, job, cover_text), pdf_path)


def file_stem(resume: dict) -> str:
    name = re.sub(r"[^A-Za-z0-9]+", "_", normalize(resume)["name"]).strip("_") or "Resume"
    return name
