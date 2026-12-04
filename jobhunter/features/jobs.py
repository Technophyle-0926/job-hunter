# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Jobs: fetch from boards, score against your profile, list, report, and the semi-automatic apply flow.

Safety rules:
  * Job boards (LinkedIn, Naukri, Indeed, Glassdoor, Shine...) are only opened in your normal browser,
    never automated, so your accounts can't get flagged.
  * Company application pages (Greenhouse, Lever, Ashby, Workday...) open in a separate job-hunter
    browser and are only *filled*; you review and click Submit yourself.
"""
from __future__ import annotations

import html
import json
import re
import time
import webbrowser
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse

from jobhunter.features import ai
from jobhunter.core import db, regions
from jobhunter.interface import ui
from jobhunter.core.db import JOB_FIELDS, clean, cut, norm, now_iso
from jobhunter.core import system
from jobhunter.features import templates

# ------------------------------------------------------------------ scoring
EXP_PATTERNS = [
    re.compile(r"(\d{1,2}(?:\.\d)?)\s*(?:-|–|to)\s*(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:yrs?|years?)", re.I),
    re.compile(r"(\d{1,2}(?:\.\d)?)\s*\+\s*(?:yrs?|years?)", re.I),
    re.compile(r"(?:minimum|min\.?|at least)\s*(?:of\s*)?(\d{1,2}(?:\.\d)?)\s*(?:yrs?|years?)", re.I),
]


def required_years(job: dict) -> float | None:
    """Smallest 'N years' requirement found (lenient: you review anyway)."""
    for t in (job.get("experience"), job.get("title"), (job.get("description") or "")[:8000]):
        if not t:
            continue
        mins = [float(m.group(1)) for p in EXP_PATTERNS for m in p.finditer(t) if float(m.group(1)) <= 20]
        if mins:
            return min(mins)
    return None


def tier_of(company: str, cfg: dict) -> tuple[str, int]:
    c = f" {norm(company)} "
    for t in cfg.get("tiers", []):
        if any(f" {norm(name)} " in c for name in t["companies"]):
            return t["label"], t["weight"]
    if any(norm(k) in c for k in cfg.get("staffing_keywords", [])):
        return "staffing/agency", cfg["default_weights"]["staffing"]
    return "startup/other", cfg["default_weights"]["other"]


def parse_date(s: str | None) -> date | None:
    try:
        return date.fromisoformat(str(s)[:10])
    except (TypeError, ValueError):
        return None


def words_in(text: str, words) -> list[str]:
    return [w for w in words if re.search(rf"(?<![a-z0-9]){re.escape(w.lower())}(?![a-z0-9])", text)]


def score_job(job: dict, cfg: dict) -> tuple[int | None, str, list[str]]:
    """Returns (score 0-100 or None if filtered out, tier label, reasons)."""
    f, p, t = cfg["filters"], cfg["profile"], cfg.get("targets", {})
    title = (job.get("title") or "").lower()
    desc = (job.get("description") or "").lower()
    company = job.get("company") or ""
    primary = [w.lower() for w in t.get("primary", [])]

    if norm(company) in {norm(x) for x in f.get("exclude_companies", [])}:
        return None, "-", ["excluded company"]
    tier, pts = tier_of(company, cfg)

    target_title = any(k in title for k in f["title_must_match_any"])
    broad_ok = (tier in f.get("top_tiers", []) and any(k in title for k in f.get("broad_titles_for_top_tiers", []))
                and any(w in desc for w in t.get("domain_words", primary)))
    if not (target_title or broad_ok):
        return None, tier, ["title not a target role"]
    for pat in f["title_exclude"]:
        if re.search(pat, title):
            return None, tier, [f"title excluded ({pat})"]
    req = required_years(job)
    if req is not None and req > f["max_required_years"]:
        return None, tier, [f"needs {req:g}+ yrs"]

    score, reasons = pts, [f"{tier} +{pts}"]
    label = (primary[0] if primary else "core").title()
    if primary and words_in(title, primary):
        score += 25; reasons.append(f"{label} title +25")
    elif words_in(title, t.get("related_titles", [])):
        score += 15; reasons.append("related title +15")
    elif words_in(title, t.get("weak_titles", [])):
        score += 5; reasons.append("weaker title +5")
    else:
        score += 6; reasons.append("broad title +6")
    if words_in(title, t.get("avoid_titles", [])) and not words_in(title, primary):
        score -= 15; reasons.append(f"{words_in(title, t['avoid_titles'])[0]} role -15")
    if primary and desc and not words_in(desc, primary) and not words_in(title, primary):
        score -= 8; reasons.append(f"no {label} in JD -8")

    hits = [k for k in cfg.get("skill_keywords", []) if k in desc]
    if hits:
        sp = min(20, 3 * len(hits)); score += sp; reasons.append(f"{len(hits)} skill matches +{sp}")

    my = p.get("years_experience", 0)
    if req is None:
        score += 4; reasons.append("exp not stated +4")
    elif req <= my + 0.5:
        score += 15; reasons.append(f"asks {req:g}+ yrs, fits +15")
    elif req <= my + 1.5:
        score += 7; reasons.append(f"asks {req:g}+ yrs, stretch +7")
    else:
        reasons.append(f"asks {req:g}+ yrs, big stretch")

    loc = (job.get("location") or "").lower()
    if job.get("is_remote") or "remote" in loc:
        score += 8; reasons.append("remote +8")
    elif any(c in loc for c in f.get("home_cities", [])):
        score += 10; reasons.append(f"{t.get('home_label', 'home city')} +10")
    elif any(c in loc for c in f.get("relocate_cities", [])):
        score += 5; reasons.append("relocation city +5")

    posted = parse_date(job.get("date_posted"))
    if posted and (date.today() - posted).days <= 3:
        score += 5; reasons.append("fresh +5")

    rating = job.get("company_rating")
    if rating:
        if rating < 3.0:
            score -= 10; reasons.append(f"rating {rating} -10")
        elif rating >= 4.0:
            score += 3; reasons.append(f"rating {rating} +3")

    for pat in f.get("red_flags", []):
        if re.search(pat, desc):
            score -= 40; reasons.append(f"RED FLAG '{pat}' -40"); break
    for pat in f.get("warn_flags", []):
        if re.search(pat, desc):
            score -= 10; reasons.append(f"warning '{pat}' -10")
    return max(0, min(100, score)), tier, reasons


# ------------------------------------------------------------------ storage
def row_to_job(r) -> dict:
    def g(k):
        return clean(r.get(k))
    salary = None
    if g("min_amount") or g("max_amount"):
        salary = f'{g("currency") or ""} {g("min_amount") or "?"}-{g("max_amount") or "?"} / {g("interval") or ""}'.strip()
    rating = g("company_rating")
    wfh = (g("work_from_home_type") or "").lower()
    return dict(
        site=g("site"), title=g("title"), company=g("company"), location=g("location"),
        url=g("job_url"), url_direct=g("job_url_direct"), description=g("description"),
        date_posted=g("date_posted"), experience=g("experience_range"),
        is_remote=1 if str(r.get("is_remote")).lower() == "true" or "remote" in wfh or "home" in wfh else 0,
        salary=salary, company_rating=float(rating) if rating else None)


def upsert(con, job: dict, cfg: dict) -> int:
    key = db.job_key(job["company"], job["title"])
    old = con.execute("SELECT * FROM jobs WHERE key=?", (key,)).fetchone()
    if old:
        merged = {k: old[k] if old[k] not in (None, "") else job.get(k) for k in JOB_FIELDS}
        if len(job.get("description") or "") > len(old["description"] or ""):
            merged["description"] = job["description"]
        score, tier, reasons = score_job(merged, cfg)
        status = old["status"]
        if status in ("new", "filtered"):
            status = "filtered" if score is None else "new"
        con.execute(f"UPDATE jobs SET {', '.join(f'{k}=?' for k in JOB_FIELDS)}, score=?, tier=?, reasons=?, status=?, "
                    "updated_at=? WHERE key=?",
                    (*[merged[k] for k in JOB_FIELDS], score, tier, "; ".join(reasons), status, now_iso(), key))
        return 0
    score, tier, reasons = score_job(job, cfg)
    con.execute(f"INSERT INTO jobs (key, {', '.join(JOB_FIELDS)}, score, tier, reasons, status, first_seen, updated_at) "
                f"VALUES (?, {', '.join('?' * len(JOB_FIELDS))}, ?, ?, ?, ?, ?, ?)",
                (key, *[job.get(k) for k in JOB_FIELDS], score, tier, "; ".join(reasons),
                 "filtered" if score is None else "new", now_iso(), now_iso()))
    return 0 if score is None else 1


# ------------------------------------------------------------------ fetch
def fetch(cfg: dict, sites: list[str] | None = None) -> tuple[int, int]:
    from jobspy import scrape_jobs
    from rich.progress import BarColumn, MofNCompleteColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn

    s = cfg["search"]
    sites = sites or s["sites"]
    runs = [(q, loc, False) for q in s["queries"] for loc in s["locations"]]
    runs += [(q, loc, True) for q in s["queries"] for loc in s.get("remote_locations", [])]
    con = db.connect(cfg["_profile"])
    total_new = scanned = 0
    summary = ui.table("Board", ("Searches", {"justify": "right"}), ("Listings", {"justify": "right"}),
                       ("New matches", {"justify": "right", "style": "bold green"}), "Problems")
    with Progress(SpinnerColumn(), TextColumn("[bold]{task.description:<10}"), BarColumn(), MofNCompleteColumn(),
                  TextColumn("[dim]{task.fields[status]}"), TimeElapsedColumn(), console=ui.console) as prog:
        tasks = {site: prog.add_task(site, total=len(runs), status="waiting") for site in sites}
        for site in sites:
            found = added_site = 0
            errors = []
            for q, loc, remote in runs:
                prog.update(tasks[site], status=f"{q} · {loc}{' (remote)' if remote else ''}")
                try:
                    df = scrape_jobs(site_name=[site], search_term=q, google_search_term=f"{q} jobs in {loc}",
                                     location=loc, is_remote=remote, results_wanted=s.get("results_per_search", 25),
                                     hours_old=s.get("hours_old", 72), country_indeed=s.get("country_indeed", "India"),
                                     linkedin_fetch_description=s.get("fetch_descriptions", True),
                                     fetch_description=s.get("fetch_descriptions", True), verbose=0)
                except Exception as e:  # one board failing shouldn't stop the run
                    errors.append(f"{type(e).__name__}: {str(e)[:60]}")
                    prog.advance(tasks[site])
                    continue
                for _, r in df.iterrows():
                    job = row_to_job(r)
                    if job["title"] and job["company"]:
                        added_site += upsert(con, job, cfg)
                        scanned += 1
                found += len(df)
                con.commit()
                prog.update(tasks[site], advance=1, status=f"{found} found · {added_site} new")
                time.sleep(s.get("pause_seconds", 2))
            prog.update(tasks[site], status=f"done · {found} found · {added_site} new")
            total_new += added_site
            summary.add_row(site, str(len(runs)), str(found), str(added_site), cut("; ".join(sorted(set(errors))), 50))
    ui.console.print(summary)
    return total_new, scanned


# ------------------------------------------------------------------ queries & views
def query(con, cfg, status: str | None = "new", min_score: int | None = None, limit: int = 50):
    sql, params = "SELECT rowid AS id, * FROM jobs WHERE status != 'filtered'", []
    if status:
        sql += " AND status = ?"; params.append(status)
    ms = (cfg["filters"]["min_score"] if status == "new" else 0) if min_score is None else min_score
    sql += " AND score >= ? ORDER BY score DESC, first_seen DESC LIMIT ?"
    params += [ms, limit]
    return con.execute(sql, params).fetchall()


def get(con, job_id: int):
    return con.execute("SELECT rowid AS id, * FROM jobs WHERE rowid=?", (job_id,)).fetchone()


def set_status(con, job_id: int, status: str, note: str | None = None):
    if note is None:
        con.execute("UPDATE jobs SET status=?, updated_at=? WHERE rowid=?", (status, now_iso(), job_id))
    else:
        con.execute("UPDATE jobs SET status=?, updated_at=?, notes=? WHERE rowid=?", (status, now_iso(), note, job_id))
    con.commit()


TIER_STYLE = {"big tech": "bold magenta", "big4": "bold cyan", "mnc": "bold blue", "product": "green",
              "service": "yellow", "staffing/agency": "dim", "startup/other": "white"}


def jobs_table(rows):
    t = ui.table(("ID", {"justify": "right", "style": "dim"}), "Score", "Tier", "Title", "Company", "Location", "Site", "Status")
    for r in rows:
        red = "RED FLAG" in (r["reasons"] or "")
        t.add_row(str(r["id"]), ui.score_bar(r["score"], 8),
                  f"[{TIER_STYLE.get(r['tier'], 'white')}]{r['tier']}[/]",
                  ("[red]⚠ [/]" if red else "") + ui.link(r["url"], cut(r["title"], 42)),
                  cut(r["company"], 24), cut(r["location"], 20), r["site"] or "", r["status"])
    return t


def job_card(r):
    from rich.panel import Panel

    reasons = "  ".join(f"[red]{x}[/]" if ("-" in x.split()[-1] or "FLAG" in x) else f"[green]{x}[/]"
                        for x in (r["reasons"] or "").split("; ") if x)
    meta = " · ".join(x for x in [r["location"] or "-", f"exp: {r['experience'] or '?'}",
                                  f"posted: {(r['date_posted'] or '?')[:10]}", r["site"], r["salary"]] if x)
    body = (f"[bold]{r['title']}[/]  @  [bold]{r['company']}[/]  [{TIER_STYLE.get(r['tier'], 'white')}]({r['tier']})[/]\n"
            f"[dim]{meta}[/]\n{reasons}\n{ui.link(r['url'])}\n\n" + cut(r["description"], 650))
    return Panel(body, title=f"#{r['id']}", subtitle=ui.score_bar(r["score"]), border_style=ui.ACCENT, padding=(0, 1))


def report(cfg) -> Path:
    con = db.connect(cfg["_profile"])
    rows = query(con, cfg, status=None, min_score=cfg["filters"]["min_score"], limit=2000)
    out = cfg["_profile"].out
    out.mkdir(parents=True, exist_ok=True)
    e = lambda v: html.escape(str(v or ""))  # noqa: E731
    trs = "".join(
        f"<tr><td>{r['id']}</td><td><b>{r['score']}</b></td><td>{e(r['tier'])}</td>"
        f"<td><a href='{e(r['url'])}' target=_blank>{e(r['title'])}</a></td><td>{e(r['company'])}</td>"
        f"<td>{e(r['location'])}</td><td>{e(r['experience'])}</td><td>{e((r['date_posted'] or '')[:10])}</td>"
        f"<td>{e(r['site'])}</td><td>{e(r['status'])}</td><td class=r>{e(r['reasons'])}</td></tr>" for r in rows)
    page = f"""<!doctype html><meta charset=utf-8><title>Job Hunter Report</title>
<style>body{{font:14px system-ui,sans-serif;margin:20px;background:#fafafa;color:#222}}table{{border-collapse:collapse;width:100%;background:#fff}}
td,th{{border-bottom:1px solid #e5e5e5;padding:6px 8px;text-align:left;vertical-align:top}}th{{background:#f0f3f8;position:sticky;top:0}}
.r{{color:#666;font-size:12px;max-width:360px}}input{{padding:6px 10px;width:320px;margin:0 0 12px}}a{{color:#2457a6}}</style>
<h2>Job Hunter: {len(rows)} jobs (score ≥ {cfg['filters']['min_score']}), {datetime.now():%d %b %Y %H:%M}</h2>
<input id=q placeholder="Filter (company, title, status…)" oninput="for(const tr of document.querySelectorAll('tbody tr'))tr.style.display=tr.innerText.toLowerCase().includes(this.value.toLowerCase())?'':'none'">
<p>Apply with <code>jh jobs apply ID</code>.</p>
<table><thead><tr><th>ID</th><th>Score</th><th>Tier</th><th>Title</th><th>Company</th><th>Location</th><th>Exp</th><th>Posted</th><th>Site</th><th>Status</th><th>Why</th></tr></thead><tbody>{trs}</tbody></table>"""
    path = out / "report.html"
    path.write_text(page, encoding="utf-8")
    return path


def rescore(cfg) -> int:
    con, n = db.connect(cfg["_profile"]), 0
    for r in con.execute("SELECT rowid AS id, * FROM jobs").fetchall():
        score, tier, reasons = score_job(dict(r), cfg)
        status = r["status"]
        if status in ("new", "filtered"):
            status = "filtered" if score is None else "new"
        con.execute("UPDATE jobs SET score=?, tier=?, reasons=?, status=? WHERE rowid=?",
                    (score, tier, "; ".join(reasons), status, r["id"]))
        n += 1
    con.commit()
    return n


def duplicates(con, row) -> list:
    """Earlier applications to the same company with a similar title (reposts on another board)."""
    words = set(norm(row["title"]).split()) - {"developer", "engineer", "and", "the", "for", "app"}
    out = []
    for r in con.execute("SELECT rowid AS id, * FROM jobs WHERE status IN ('applied','interview','offer','rejected') "
                         "AND rowid != ?", (row["id"],)).fetchall():
        if norm(r["company"]) == norm(row["company"]) and (not words or words & set(norm(r["title"]).split())):
            out.append(r)
    return out


def followups(con, days: int = 7):
    return con.execute("SELECT rowid AS id, * FROM jobs WHERE status='applied' AND updated_at <= datetime('now', ?) "
                       "ORDER BY updated_at", (f"-{days} days",)).fetchall()


# ------------------------------------------------------------------ tailoring
TAG_HINTS = {
    "fintech": ["fintech", "trading", "broking", "stock", "bank", "payment", "finance", "financial", "wealth", "invest"],
    "trading": ["trading", "stock", "broking", "market data", "order"],
    "webview": ["webview", "web view", "hybrid"],
    "charts": ["chart", "visualization", "visualisation", "dashboard", "graph"],
    "localization": ["localization", "localisation", "l10n", "i18n", "rtl", "arabic", "multilingual"],
    "ci": ["ci/cd", "cicd", "pipeline", "gitlab", "github actions", "fastlane", "codemagic", "devops", "release"],
    "realtime": ["real-time", "realtime", "socket", "websocket", "live"],
    "notifications": ["push notification", "fcm", "onesignal", "notification"],
    "auth": ["oauth", "sso", "authentication", "jwt", "login", "security"],
    "oauth": ["oauth", "sso", "azure", "entra", "identity"],
    "plugin": ["plugin", "platform channel", "method channel", "native module", "sdk"],
    "native": ["native", "platform channel", "method channel"],
    "kotlin": ["kotlin"], "swift": ["swift", "swiftui"], "java": ["java"],
    "android": ["android", "play store", "gradle"],
    "dashboard": ["dashboard", "analytics", "admin"],
    "web": ["flutter web", "web app", "pwa", "responsive"],
    "firebase": ["firebase", "firestore", "crashlytics"],
    "migration": ["migration", "migrate", "upgrade", "legacy", "maintain"],
    "maintenance": ["maintenance", "bug fix", "support"],
    "package": ["package", "pub.dev", "library", "sdk"],
    "open-source": ["open source", "open-source", "github"],
    "security": ["security", "encryption", "secure", "biometric"],
    "clean-architecture": ["clean architecture", "solid", "architecture", "design pattern"],
    "cross-platform": ["cross-platform", "cross platform", "desktop", "windows", "web"],
}


def relevance(item: dict, text: str, keywords: list[str]) -> int:
    tags = item.get("tags", []) or []
    score = sum(1 for t in tags if any(k in text for k in TAG_HINTS.get(t, [t.lower()])))
    if not tags:  # converted resumes have no tags: compare the item's own words with the job
        own = " ".join([item.get("name", ""), item.get("tagline", ""), item.get("description", "")]
                       + list(item.get("bullets", []))).lower()
        score = sum(1 for k in keywords if k in own and k in text)
    return score


def tailor(base: dict, job: dict, cfg: dict, ai_out: dict | None) -> dict:
    from jobhunter.features.resume.schema import normalize

    r = normalize(base)
    text = f"{job.get('title') or ''} {job.get('description') or ''}".lower()
    kws = [k.lower() for k in cfg.get("skill_keywords", [])]

    def reorder(items, get=lambda x: x):
        # Original order = your priority. An item only moves up when clearly more relevant (1 point = 1.5 places).
        ranked = sorted(enumerate(items), key=lambda ip: ip[0] - 1.5 * relevance(get(ip[1]), text, kws))
        return [p for _, p in ranked]
    for exp in r["experience"]:
        exp["projects"] = reorder(exp["projects"])
        exp["bullets"] = reorder(exp["bullets"], lambda b: {"bullets": [b]})
    r["projects"] = reorder(r["projects"])
    t = cfg.get("targets", {})
    title = (job.get("title") or "").lower()
    if t.get("alt_title") and not words_in(title, t.get("primary", [])) and words_in(title, t.get("related_titles", [])):
        r["title"] = t["alt_title"]
    if ai_out and ai_out.get("summary"):
        r["summary"] = ai_out["summary"].strip()
    return r


# ------------------------------------------------------------------ answers & cover note
def standard_answers(cfg: dict, resume: dict) -> dict:
    from jobhunter.features.resume.schema import normalize

    p, r = cfg["profile"], normalize(resume)
    c = r["contact"]
    first, _, last = r["name"].partition(" ")
    url = lambda v: (v if v.startswith("http") else f"https://{v}") if v else ""  # noqa: E731
    label = (cfg.get("targets", {}).get("primary") or ["Relevant"])[0].title()
    ans = {
        "Full name": r["name"], "First name": first, "Last name": last,
        "Email": c["email"], "Phone": c["phone"], "Current location": c["location"],
        "LinkedIn": url(c["linkedin"]), "GitHub": url(c["github"]), "Portfolio": url(c["portfolio"]),
        "Current company": p.get("current_company", ""), "Current title": p.get("current_title", ""),
        "Total experience (years)": str(p.get("years_experience", "")),
        f"{label} experience (years)": str(p.get("years_experience", "")),
        "Notice period": f'{p.get("notice_period_days", "")} days' if p.get("notice_period_days") is not None else "",
        "Current CTC": regions.salary_text(p.get("current_ctc_lpa"), cfg),
        "Expected CTC": regions.salary_text(p.get("expected_ctc_lpa"), cfg),
        "Willing to relocate": "Yes" if p.get("willing_to_relocate") else "No",
        "Highest education": p.get("highest_education", ""),
        "Work authorization": p.get("work_authorization", ""),
    }
    return {k: v for k, v in ans.items() if v}


def cover_note(cfg: dict, job: dict, resume: dict) -> str:
    return templates.fill(cfg["cover_note_template"], cfg, resume, company=job.get("company") or "your",
                     title=job.get("title") or "open").strip()


AI_PROMPT = """You are helping a job applicant prepare ONE application.
Use ONLY facts present in RESUME_JSON. Never invent employers, skills, tools, numbers, degrees or experience.
If the job asks for something the resume doesn't show, put it in "gaps"; do not claim it.

Return ONLY one JSON object (no markdown fences, no commentary) with exactly these keys:
  "summary": resume summary tailored to this job: 2-3 sentences, at most MAX_CHARS characters, same voice as the current summary.
  "cover_note": 110-170 word note to the hiring team. Plain text, specific to this job, no placeholders, no cliches like "I am writing to express". Sign off as "NAME".
  "fit_points": list of 3 short strings, each linking one job requirement to concrete resume evidence.
  "gaps": list of job requirements the resume does not show (empty list if none).
  "screening_answers": object mapping each explicit screening question found in the job post to a short honest answer (empty object if none).
"""


def ai_for_job(cfg: dict, job: dict, resume: dict, workdir: Path) -> dict | None:
    max_chars = int(max(len(resume.get("summary") or ""), 200) * 1.1)
    payload = {k: job.get(k) for k in ("title", "company", "location")}
    payload["description"] = (job.get("description") or "(no description available)")[:7000]
    prompt = (AI_PROMPT.replace("MAX_CHARS", str(max_chars)).replace("NAME", resume.get("name", ""))
              + "\nJOB:\n" + json.dumps(payload, ensure_ascii=False, indent=1)
              + "\n\nRESUME_JSON:\n" + json.dumps(resume, ensure_ascii=False))
    raw = ai.ask(prompt, cfg, workdir, "Tailoring summary and cover note")
    if not raw:
        return None
    (workdir / "ai_raw.txt").write_text(raw, encoding="utf-8")
    data = ai.parse_json(raw)
    if not isinstance(data, dict):
        ui.warn("AI reply wasn't valid JSON (saved to ai_raw.txt); using templates.")
        return None
    if len(data.get("summary") or "") > max_chars:
        data["summary"] = None  # too long, would break the one-page layout
    return data


def render_sheet(job, pdf, cover_pdf, answers, cover, ai_out) -> str:
    lines = [f"# {job['title']} at {job['company']}", "", f"- Job: {job['url']}"]
    if job.get("url_direct"):
        lines.append(f"- Company page: {job['url_direct']}")
    lines += [f"- Score {job['score']} ({job['tier']}): {job['reasons']}", f"- Resume: {pdf}",
              f"- Cover letter: {cover_pdf}", "",
              "## Standard answers", *[f"- **{k}:** {v}" for k, v in answers.items()], "",
              "## Cover note (also on your clipboard)", "", cover, ""]
    if ai_out:
        if ai_out.get("fit_points"):
            lines += ["## Why I fit", *[f"- {x}" for x in ai_out["fit_points"]], ""]
        if ai_out.get("gaps"):
            lines += ["## Gaps to prepare for (don't claim these)", *[f"- {x}" for x in ai_out["gaps"]], ""]
        if ai_out.get("screening_answers"):
            lines += ["## Screening answers (AI draft, check before using)",
                      *[f"- **{q}** {a}" for q, a in ai_out["screening_answers"].items()], ""]
    return "\n".join(lines)


# ------------------------------------------------------------------ browser + autofill
JOB_BOARD_HOSTS = ("linkedin.", "naukri.", "indeed.", "glassdoor.", "shine.com", "foundit.", "monster",
                   "instahyre.", "wellfound.", "cutshort.", "google.", "timesjobs.", "apna.co", "hirist.")

AUTOFILL_RULES = [  # (regex on the field's label/name/placeholder, answer key). First match wins.
    (r"first\s*name|given\s*name|\bfname\b", "First name"),
    (r"last\s*name|surname|family\s*name|\blname\b", "Last name"),
    (r"e-?mail", "Email"),
    (r"phone|mobile|contact\s*(no|number)", "Phone"),
    (r"linked\s*in", "LinkedIn"),
    (r"git\s*hub", "GitHub"),
    (r"portfolio|website|personal\s*(site|url)|other\s*(website|url)", "Portfolio"),
    (r"notice", "Notice period"),
    (r"expected.*(ctc|salary|compensation|pay)|salary\s*expectation", "Expected CTC"),
    (r"current.*(ctc|salary|compensation)", "Current CTC"),
    (r"(total|years\s*of|relevant).*experience|experience.*(years|yrs)", "Total experience (years)"),
    (r"current\s*(company|employer|organi[sz]ation)", "Current company"),
    (r"current\s*(job\s*)?(title|designation|role|position)", "Current title"),
    (r"\blocation\b|\bcity\b", "Current location"),
    (r"full\s*name|your\s*name|^\W*name\W*$", "Full name"),
]
TEXTAREA_RULES = [(r"cover\s*letter|why .*(join|interest|us|this role)|additional\s*info|message\s*to", "__cover__")]

COLLECT_JS = """() => {
  const out = []; let i = 0;
  for (const el of document.querySelectorAll('input, textarea')) {
    const t = (el.type || 'text').toLowerCase();
    if (el.tagName === 'INPUT' && !['text','email','tel','url','number','search'].includes(t)) continue;
    if (el.disabled || el.readOnly || el.value) continue;
    const r = el.getBoundingClientRect(); if (!r.width || !r.height) continue;
    let label = '';
    if (el.id) { const l = document.querySelector(`label[for="${CSS.escape(el.id)}"]`); if (l) label = l.innerText; }
    if (!label) { const l = el.closest('label'); if (l) label = l.innerText; }
    const lb = el.getAttribute('aria-labelledby');
    if (!label && lb) label = lb.split(' ').map(id => (document.getElementById(id) || {}).innerText || '').join(' ');
    el.setAttribute('data-jh-idx', String(i));
    out.push({i, tag: el.tagName, type: t,
      parts: [label, el.getAttribute('aria-label') || '', el.placeholder || '', el.name || '', el.id || '']});
    i++;
  }
  return out;
}"""


def _match(parts: list[str], rules) -> str | None:
    for part in parts:  # visible label first, then aria-label, placeholder, name, id
        t = re.sub(r"[_\[\]\-]+", " ", part or "").strip().lower()
        if not t:
            continue
        for pat, key in rules:
            if re.search(pat, t):
                return key
    return None


def autofill(page, answers: dict, cover: str, pdf: Path, cover_pdf: Path | None = None) -> tuple[int, list[str]]:
    filled, notes = 0, []
    for frame in page.frames:  # Greenhouse etc. are often embedded in an iframe
        try:
            fields = frame.evaluate(COLLECT_JS)
        except Exception:
            continue
        for fld in fields:
            if fld["tag"] == "TEXTAREA":
                value = cover if _match(fld["parts"], TEXTAREA_RULES) == "__cover__" else None
            else:
                key = _match(fld["parts"], AUTOFILL_RULES)
                value = answers.get(key) if key else None
                if fld["type"] == "number" and value and not re.fullmatch(r"[\d.]+", value):
                    value = None  # don't put "5.5 LPA" into a numeric rupee field
            if value:
                try:
                    frame.locator(f'[data-jh-idx="{fld["i"]}"]').fill(value)
                    filled += 1
                except Exception:
                    pass
        try:
            files = frame.locator("input[type=file]")
            n = files.count()
            for i in range(n):
                el = files.nth(i)
                meta = el.evaluate("e => [e.name, e.id, e.accept, (e.closest('label,fieldset,div')||{}).innerText||''].join(' ').toLowerCase()")
                if re.search(r"cover", meta):
                    if cover_pdf and not el.evaluate("e => e.files && e.files.length"):
                        el.set_input_files(str(cover_pdf)); notes.append("cover letter attached")
                elif (re.search(r"resume|\bcv\b", meta) and "cover" not in meta.split("resume")[0][-20:]) or n == 1:
                    if not el.evaluate("e => e.files && e.files.length"):
                        el.set_input_files(str(pdf)); notes.append("resume attached")
        except Exception:
            pass
    return filled, notes


def launch_browser(pw, profile_dir: Path):
    profile_dir.mkdir(parents=True, exist_ok=True)
    kw = dict(user_data_dir=str(profile_dir), headless=False, no_viewport=True)
    for channel in ("chrome", "msedge", None):  # prefer installed Chrome/Edge, else bundled Chromium
        try:
            return pw.chromium.launch_persistent_context(channel=channel, **kw) if channel \
                else pw.chromium.launch_persistent_context(**kw)
        except Exception:
            continue
    raise RuntimeError("Could not start a browser. Run `jh doctor`.")


def open_job(cfg, url: str, answers: dict, cover: str, pdf: Path, cover_pdf: Path | None = None):
    host = urlparse(url).netloc.lower()
    if any(h in host for h in JOB_BOARD_HOSTS):
        ui.info(f"Opening in your normal browser: {ui.link(url)}")
        ui.console.print("  [dim]Job boards are never automated, so your account stays safe. "
                         "Use answers.md; the cover note is on your clipboard.[/]")
        webbrowser.open(url)
        return
    from playwright.sync_api import sync_playwright

    ui.info(f"Opening the company application page in the job-hunter browser:\n  {ui.link(url)}")
    with sync_playwright() as pw:
        ctx = launch_browser(pw, cfg["_profile"].browser)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
        except Exception as e:
            ui.warn(f"Page load issue: {str(e)[:120]}")
        while True:
            c = ui.select("Go to the application form in the browser, then:",
                          [ui.Choice("Fill the form now", "fill"), ui.Choice("I'm finished, close the browser", "done")])
            if c != "fill":
                break
            target = ctx.pages[-1] if ctx.pages else page
            n, notes = autofill(target, answers, cover, pdf, cover_pdf)
            ui.ok(f"Filled {n} field(s){'; ' + ', '.join(notes) if notes else ''}. "
                  "Check everything, answer the rest, then click Submit yourself.")
        ctx.close()


def pick_url(job: dict) -> str:
    direct = job.get("url_direct")
    if direct and not any(h in urlparse(direct).netloc.lower() for h in JOB_BOARD_HOSTS):
        return direct  # company's own careers/ATS page: can be autofilled
    return job["url"]


def apply(cfg: dict, con, row) -> None:
    from jobhunter.features.resume import render

    job = dict(row)
    prof = cfg["_profile"]
    dups = duplicates(con, row)
    if dups:
        ui.warn("You already applied to " + "; ".join(f"#{d['id']} {d['title']} ({d['status']})" for d in dups[:3])
                + f" at {job['company']}.")
        if ui.interactive() and not ui.confirm("Continue anyway?", default=False):
            return
    slug = re.sub(r"[^a-z0-9]+", "-", (job.get("company") or "company").lower()).strip("-")[:40]
    folder = prof.out / "applications" / f"{job['id']:04d}-{slug}"
    folder.mkdir(parents=True, exist_ok=True)
    base = json.loads(prof.resume.read_text(encoding="utf-8"))

    ui.title(f"Applying: {job['title']}", f"{job['company']} · {job['location'] or ''}")
    ai_out = ai_for_job(cfg, job, base, folder)
    tailored = tailor(base, job, cfg, ai_out)
    stem = render.file_stem(tailored)
    with ui.console.status("Building your tailored resume…"):
        pdf, pages, _ = render.build(tailored, folder / f"{stem}_Resume.pdf")
        if pages > 1 and tailored["summary"] != base.get("summary"):
            tailored["summary"] = base.get("summary", "")  # keep it to one page
            pdf, pages, _ = render.build(tailored, pdf)
    (folder / "resume.json").write_text(json.dumps(tailored, indent=2, ensure_ascii=False), encoding="utf-8")

    cover = ((ai_out or {}).get("cover_note") or "").strip() or cover_note(cfg, job, tailored)
    with ui.console.status("Building the cover letter…"):
        cover_pdf = render.build_cover_letter(tailored, job, cover, folder / f"{stem}_Cover_Letter.pdf")
    answers = standard_answers(cfg, base)
    (folder / "answers.md").write_text(render_sheet(job, pdf, cover_pdf, answers, cover, ai_out), encoding="utf-8")
    clip = system.copy_to_clipboard(cover)

    ui.ok(f"Tailored resume  {ui.link(pdf.as_uri(), str(pdf))}" + ("" if pages == 1 else f"  [yellow]({pages} pages)[/]"))
    ui.ok(f"Cover letter     {ui.link(cover_pdf.as_uri(), str(cover_pdf))}")
    ui.ok(f"Answers sheet    {ui.link((folder / 'answers.md').as_uri(), str(folder / 'answers.md'))}")
    ui.ok("Cover note copied to clipboard" if clip else "Cover note is in answers.md")
    if ai_out and ai_out.get("gaps"):
        ui.warn("Gaps to prepare for (don't claim them): " + "; ".join(map(str, ai_out["gaps"])))

    open_job(cfg, pick_url(job), answers, cover, pdf, cover_pdf)
    if ui.interactive() and ui.confirm("Did you submit the application?", default=False):
        set_status(con, job["id"], "applied", str(folder))
        ui.ok("Marked as applied.")
    else:
        ui.info(f"Not marked. If you apply later: [bold]jh jobs mark {job['id']} applied[/]")
