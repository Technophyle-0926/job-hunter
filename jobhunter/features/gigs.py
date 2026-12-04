# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Weekend freelancing: find small gigs that fit Saturday + Sunday and match your resume.

Sources:
  * Freelancer.com: official public API (no login), searched automatically.
  * Remotive: public API, contract / part-time / freelance roles only.
  * Upwork, PeoplePerHour, Guru, Truelancer, Fiverr: they don't allow scripts, so saved searches are
    only opened in your normal browser.
Nothing logs in, bids or sends messages for you.
"""
from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
import webbrowser
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from jobhunter.features import ai
from jobhunter.core import db
from jobhunter.interface import ui
from jobhunter.core.db import clean, cut, now_iso
from jobhunter.core import system
from jobhunter.features import templates

UA = "job-hunter/2.0 (personal freelance search script)"
COLS = ("platform", "title", "url", "description", "kind", "budget", "usd_min", "usd_max", "skills", "bids",
        "avg_bid", "posted")


def has(text: str, phrase: str) -> bool:
    return re.search(rf"(?<![a-z0-9]){re.escape(phrase.lower())}(?![a-z0-9])", text) is not None


def hits(text: str, phrases) -> list[str]:
    return [p for p in phrases if has(text, p)]


def get_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


# ------------------------------------------------------------------ sources
def fetch_freelancer(fc: dict, query: str) -> list[dict]:
    params = [("query", query), ("limit", "50"), ("full_description", "true"), ("job_details", "true"),
              ("from_time", str(int(time.time()) - fc.get("hours_old", 72) * 3600)),
              ("project_types[]", "fixed"), ("project_types[]", "hourly")]
    d = get_json("https://www.freelancer.com/api/projects/0.1/projects/active/?" + urllib.parse.urlencode(params))
    out = []
    for p in d.get("result", {}).get("projects", []):
        if p.get("upgrades", {}).get("fulltime") or p.get("nonpublic") or p.get("status") != "active":
            continue
        cur = p.get("currency") or {}
        rate = cur.get("exchange_rate") or 1.0
        b = p.get("budget") or {}
        lo, hi = b.get("minimum"), b.get("maximum")
        sign, code = cur.get("sign", ""), cur.get("code", "")
        per = "/hr" if p.get("type") == "hourly" else ""
        budget = f"{sign}{lo:g}" + (f"-{hi:g}" if hi else "+") + f" {code}{per}" if lo else "?"
        bs = p.get("bid_stats") or {}
        hpi = (p.get("hourly_project_info") or {}).get("commitment") or {}
        out.append({
            "key": f"freelancer:{p['id']}", "platform": "Freelancer", "title": p.get("title"),
            "url": f"https://www.freelancer.com/projects/{p.get('seo_url')}",
            "description": p.get("description") or p.get("preview_description"),
            "kind": p.get("type"), "budget": budget,
            "usd_min": round(lo * rate, 2) if lo else None, "usd_max": round(hi * rate, 2) if hi else None,
            "skills": ", ".join(j.get("name", "") for j in p.get("jobs") or []),
            "bids": bs.get("bid_count"), "avg_bid": f"{sign}{bs['bid_avg']:.0f}" if bs.get("bid_avg") else None,
            "posted": datetime.fromtimestamp(p.get("time_submitted") or time.time(), timezone.utc).isoformat(timespec="minutes"),
            "_urgent": bool(p.get("urgent") or p.get("upgrades", {}).get("urgent")),
            "_hours_week": hpi.get("hours") if hpi.get("interval") == "week" else None,
        })
    return out


def fetch_remotive(fc: dict) -> list[dict]:
    out = []
    for q in fc.get("remotive_queries", ["developer"]):
        d = get_json("https://remotive.com/api/remote-jobs?" + urllib.parse.urlencode({"search": q, "limit": 50}))
        for j in d.get("jobs", []):
            if j.get("job_type") not in ("contract", "part_time", "freelance"):
                continue
            desc = re.sub(r"<[^>]+>", " ", j.get("description") or "")
            out.append({
                "key": f"remotive:{j['id']}", "platform": "Remotive", "title": f"{j.get('title')} @ {j.get('company_name')}",
                "url": j.get("url"), "description": re.sub(r"\s+", " ", desc).strip(),
                "kind": j.get("job_type"), "budget": clean(j.get("salary")) or "?", "usd_min": None, "usd_max": None,
                "skills": ", ".join(j.get("tags") or []), "bids": None, "avg_bid": None,
                "posted": j.get("publication_date"), "_urgent": False, "_hours_week": None,
                "_location": j.get("candidate_required_location"),
            })
        time.sleep(1)
    return out


# ------------------------------------------------------------------ scoring
def score_gig(g: dict, cfg: dict) -> tuple[int | None, list[str]]:
    fc = cfg["freelance"]
    title = (g.get("title") or "").lower()
    text = f"{title} {g.get('skills') or ''} {g.get('description') or ''}".lower()
    head = f"{title} {g.get('skills') or ''}".lower()
    why: list[str] = []

    if hits(title, fc.get("non_dev_titles", [])):
        return None, ["not a developer gig"]
    if not any(has(head, w) for w in fc.get("gate_words", [])):
        return None, ["not your kind of work"]
    loc = (g.get("_location") or "").lower()
    if loc and not any(w in loc for w in fc.get("ok_locations", ["worldwide", "anywhere", "global"])):
        return None, [f"location: {g.get('_location')}"]
    if hits(text, fc["weekday_flags"]) and g["kind"] != "fixed":
        return None, ["needs weekday / full-time hours"]
    if g["kind"] == "fixed" and g.get("usd_max") is not None and g["usd_max"] < fc["min_budget_usd"]:
        return None, [f"budget too low (${g['usd_max']:.0f})"]
    if g["kind"] == "hourly" and g.get("usd_max") is not None and g["usd_max"] < 5:
        return None, ["pays under $5/hr"]

    s = 0
    primary = any(has(text, w) for w in fc.get("primary", []))
    label = "/".join(w.title() for w in fc.get("primary", [])[:2]) or "core skill"
    if primary:
        s += 30; why.append(f"{label} +30")
    elif hits(text, fc.get("secondary", [])):
        s += 12; why.append("related skill +12")
    else:
        s += 5; why.append("generic +5")
    skills = hits(text, cfg.get("skill_keywords", []))
    if skills:
        pts = min(3 * len(skills), 21); s += pts; why.append(f"skills {','.join(skills[:6])} +{pts}")
    # Small, well-defined tasks fit a weekend; building a whole app doesn't, however cheap the client is.
    good_t = hits(title, fc["good_fit"])
    good_d = [w for w in hits(text, fc["good_fit"]) if w not in good_t]
    pts = min(6 * len(good_t), 18) + min(len(good_d), 5)
    if pts:
        s += pts; why.append(f"task-sized ({','.join((good_t + good_d)[:4])}) +{pts}")
    full = hits(title, fc["full_build"]) or (not good_t and hits(text, ["from scratch", "complete app", "full app", "end-to-end"]))
    if full:
        s -= 20; why.append(f"whole build ({','.join(full[:2])}), more than a weekend -20")
    elif not good_t and any(has(title, w) for w in fc.get("build_nouns", ["app"])):
        full = ["new build"]
        s -= 12; why.append("looks like a new build -12")
    foreign = hits(text, fc.get("foreign_stack", []))
    if foreign and not primary:
        s -= 15; why.append(f"other stack ({','.join(foreign[:3])}) -15")

    hi = g.get("usd_max") or g.get("usd_min")
    if g["kind"] == "fixed" and hi:
        if full:
            pass
        elif hi <= fc["weekend_fixed_max_usd"]:
            s += 15; why.append(f"fits 1-2 weekends (≤${fc['weekend_fixed_max_usd']}) +15")
        elif hi <= fc["big_fixed_usd"]:
            s += 5; why.append("medium project +5")
        else:
            s -= 15; why.append(f"big project (${hi:.0f}), likely weeks -15")
    if g["kind"] == "hourly":
        hw = g.get("_hours_week")
        if hw and hw <= fc["weekend_hours"]:
            s += 10; why.append(f"{hw}h/week +10")
        if hi and hi < fc["hourly_rate_usd"]:
            s -= 8; why.append(f"below your ${fc['hourly_rate_usd']}/hr -8")
    if hits(text, fc["weekday_flags"]):
        s -= 15; why.append("mentions weekday hours -15")
    if g.get("_urgent") or hits(text, fc["rush_flags"]):
        s -= 10; why.append("rush deadline -10")
    bids = g.get("bids")
    if bids is not None:
        if bids <= 15:
            s += 8; why.append(f"{bids} bids +8")
        elif bids > 2 * fc["max_bids"]:
            s -= 18; why.append(f"very crowded ({bids} bids) -18")
        elif bids > fc["max_bids"]:
            s -= 10; why.append(f"crowded ({bids} bids) -10")
    try:
        age_h = (datetime.now(timezone.utc) - datetime.fromisoformat(g["posted"].replace("Z", "+00:00"))
                 .astimezone(timezone.utc)).total_seconds() / 3600
        if age_h <= 24:
            s += 10; why.append("posted <24h +10")
        elif age_h <= 72:
            s += 4; why.append("posted <3d +4")
    except Exception:
        pass
    scam = hits(text, fc["scam_flags"])
    if scam:
        s -= 40; why.append(f"RED FLAG ({','.join(scam[:3])}) -40")
    return s, why


def upsert(con, g: dict, cfg: dict) -> bool:
    score, why = score_gig(g, cfg)
    row = con.execute("SELECT status FROM gigs WHERE key=?", (g["key"],)).fetchone()
    status = "filtered" if score is None else "new"
    if row:
        if row["status"] in ("new", "filtered"):
            con.execute(f"UPDATE gigs SET {', '.join(c + '=?' for c in COLS)}, score=?, reasons=?, status=?, updated_at=? WHERE key=?",
                        (*[g.get(c) for c in COLS], score, "; ".join(why), status, now_iso(), g["key"]))
        return False
    con.execute(f"INSERT INTO gigs (key, {', '.join(COLS)}, score, reasons, status, first_seen, updated_at) "
                f"VALUES (?, {', '.join('?' * len(COLS))}, ?, ?, ?, ?, ?)",
                (g["key"], *[g.get(c) for c in COLS], score, "; ".join(why), status, now_iso(), now_iso()))
    return status == "new"


# ------------------------------------------------------------------ operations
def next_weekend(today: date | None = None) -> tuple[date, date]:
    t = today or date.today()
    # Saturday -> this weekend; Sunday or a weekday -> the coming Saturday (Sunday is too late to start)
    sat = t + timedelta(days=(5 - t.weekday()) % 7 or (0 if t.weekday() == 5 else 7))
    return sat, sat + timedelta(days=1)


def fetch(cfg: dict) -> tuple[int, int]:
    from rich.progress import BarColumn, MofNCompleteColumn, Progress, SpinnerColumn, TextColumn

    fc, con = cfg["freelance"], db.connect(cfg["_profile"])
    found = new = 0
    batches = [(f"Freelancer · {q}", lambda q=q: fetch_freelancer(fc, q)) for q in fc["queries"]]
    if fc.get("remotive", True):
        batches.append(("Remotive · contract/part-time", lambda: fetch_remotive(fc)))
    summary = ui.table("Source", ("Listings", {"justify": "right"}), ("New matches", {"justify": "right", "style": "bold green"}))
    with Progress(SpinnerColumn(), TextColumn("[bold]{task.description}"), BarColumn(), MofNCompleteColumn(),
                  console=ui.console, transient=True) as prog:
        task = prog.add_task("Searching", total=len(batches))
        for label, fn in batches:
            prog.update(task, description=label)
            try:
                items = fn()
            except Exception as e:
                summary.add_row(label, "[red]failed[/]", cut(f"{type(e).__name__}: {e}", 40))
                prog.advance(task)
                continue
            added = sum(upsert(con, g, cfg) for g in items)
            con.commit()
            found += len(items); new += added
            summary.add_row(label, str(len(items)), str(added))
            prog.advance(task)
            time.sleep(1.5)
    ui.console.print(summary)
    return new, found


def query(con, cfg, status: str | None = "new", limit: int = 40):
    sql, p = "SELECT rowid AS id, * FROM gigs WHERE status != 'filtered'", []
    if status:
        sql += " AND status=?"; p.append(status)
        if status == "new":
            sql += " AND score >= ?"; p.append(cfg["freelance"]["min_score"])
    sql += " ORDER BY score DESC, posted DESC LIMIT ?"; p.append(limit)
    return con.execute(sql, p).fetchall()


def get(con, gid: int):
    return con.execute("SELECT rowid AS id, * FROM gigs WHERE rowid=?", (gid,)).fetchone()


def set_status(con, gid, status):
    con.execute("UPDATE gigs SET status=?, updated_at=? WHERE rowid=?", (status, now_iso(), gid))
    con.commit()


def rescore(cfg) -> int:
    con, n = db.connect(cfg["_profile"]), 0
    for r in con.execute("SELECT rowid AS id, * FROM gigs").fetchall():
        score, why = score_gig(dict(r), cfg)
        status = r["status"] if r["status"] not in ("new", "filtered") else ("filtered" if score is None else "new")
        con.execute("UPDATE gigs SET score=?, reasons=?, status=? WHERE rowid=?", (score, "; ".join(why), status, r["id"]))
        n += 1
    con.commit()
    return n


def gigs_table(rows):
    t = ui.table(("ID", {"justify": "right", "style": "dim"}), "Score", "Title", "Budget", ("Bids", {"justify": "right"}),
                 "Posted", "Site", "Status")
    for r in rows:
        red = "RED FLAG" in (r["reasons"] or "")
        t.add_row(f"G{r['id']}", ui.score_bar(r["score"], 8), ("[red]⚠ [/]" if red else "") + ui.link(r["url"], cut(r["title"], 44)),
                  cut(r["budget"], 22), "-" if r["bids"] is None else str(r["bids"]), (r["posted"] or "")[:10],
                  r["platform"], r["status"])
    return t


def gig_card(r):
    from rich.panel import Panel

    reasons = "  ".join(f"[red]{x}[/]" if ("-" in x.split()[-1] or "FLAG" in x) else f"[green]{x}[/]"
                        for x in (r["reasons"] or "").split("; ") if x)
    meta = f"{r['platform']} · {r['kind']} · budget {r['budget']}" + (
        f" · {r['bids']} bids, avg {r['avg_bid']}" if r["bids"] is not None else "") + f" · posted {(r['posted'] or '?')[:16].replace('T', ' ')}"
    body = (f"[bold]{r['title']}[/]\n[dim]{meta}[/]\n" + (f"[dim]skills: {cut(r['skills'], 100)}[/]\n" if r["skills"] else "")
            + f"{reasons}\n{ui.link(r['url'])}\n\n{cut(r['description'], 650)}")
    return Panel(body, title=f"G{r['id']}", subtitle=ui.score_bar(r["score"]), border_style=ui.ACCENT, padding=(0, 1))


PROPOSAL_PROMPT = """You are helping a freelancer write ONE short proposal for a gig.
Use ONLY facts from RESUME_JSON. Never invent clients, numbers, years or skills. Do not mention employer names.
The freelancer works on this ONLY on weekends (Saturday and Sunday, about WEEKEND_HOURS hours per weekend) and must say so
honestly, with a realistic delivery plan in weekends. Plain, friendly English, no buzzwords, no "I hope this finds you well".
Sign off as NAME. Reply with ONLY a JSON object:
{"proposal": "<=170 words, starts by restating the client's need in one line, then 2-3 relevant resume facts, then a weekend plan>",
 "questions": ["2-3 short clarifying questions for the client"],
 "weekends_needed": "e.g. 1, 1-2, 3+",
 "weekend_feasible": "yes" | "no" | "unclear",
 "risk_notes": ["anything that makes this a bad fit or risky, e.g. weekday calls, vague scope, red flags"],
 "suggested_bid": "a price or hourly rate with one-line reasoning, near RATE USD/hr for hourly work"}
"""


def skill_items(resume: dict) -> list[str]:
    items = []
    for row in resume.get("skills") or []:
        value = row[1] if isinstance(row, (list, tuple)) and len(row) > 1 else row
        for part in re.split(r"[,·;]", re.sub(r"\([^)]*\)", "", str(value))):
            part = part.strip()
            if 1 < len(part) <= 30:
                items.append(part)
    return items


def template_proposal(cfg, g, resume) -> str:
    fc = cfg["freelance"]
    sat, sun = next_weekend()
    text = f"{g['title']} {g['description'] or ''}".lower()
    relevant = [s for s in skill_items(resume) if has(text, s.lower())][:5]
    rel = f" Relevant to your project: {', '.join(relevant)}." if relevant else ""
    return (f"Hi, I read your post about \"{g['title']}\".\n\n"
            f"I'm {templates.pitch(cfg, resume)}{rel}\n\n"
            f"I take freelance work on weekends, so I'd work on this on Sat {sat:%d %b} and Sun {sun:%d %b} "
            f"(about {fc['weekend_hours']} hours) and send you an update at the end of each day. "
            f"If the scope is bigger, I'll split it into weekend milestones.\n\n"
            f"Could you share [the repo / screens / exact issue] so I can confirm the estimate?\n\nThanks,\n{resume.get('name', '')}")


def propose(cfg, row) -> Path:
    prof, fc = cfg["_profile"], cfg["freelance"]
    resume = json.loads(prof.resume.read_text(encoding="utf-8"))
    slug = re.sub(r"[^a-z0-9]+", "-", (row["title"] or "gig").lower()).strip("-")[:40]
    folder = prof.out / "gigs" / f"G{row['id']:04d}-{slug}"
    folder.mkdir(parents=True, exist_ok=True)
    prompt = (PROPOSAL_PROMPT.replace("WEEKEND_HOURS", str(fc["weekend_hours"])).replace("RATE", str(fc["hourly_rate_usd"]))
              .replace("NAME", resume.get("name", ""))
              + "\nGIG:\n" + json.dumps({k: row[k] for k in ("title", "budget", "kind", "skills", "bids", "avg_bid")}
                                         | {"description": (row["description"] or "")[:6000]}, ensure_ascii=False, indent=1)
              + "\n\nRESUME_JSON:\n" + json.dumps(resume, ensure_ascii=False))
    raw = ai.ask(prompt, cfg, folder, "Drafting the proposal")
    out = ai.parse_json(raw) if raw else None
    if raw:
        (folder / "ai_raw.txt").write_text(raw, encoding="utf-8")
    if not isinstance(out, dict) or not out.get("proposal"):
        out = None
    proposal = (out or {}).get("proposal") or template_proposal(cfg, row, resume)

    lines = [f"# {row['title']}", "", f"- Platform: {row['platform']} ({row['kind']}), budget {row['budget']}",
             f"- Link: {row['url']}", f"- Score {row['score']}: {row['reasons']}", "", "## Proposal (copied to clipboard)", "", proposal, ""]
    if out:
        lines += ["## Questions for the client", *[f"- {q}" for q in out.get("questions") or []], "",
                  "## Fit", f"- Weekends needed: {out.get('weekends_needed')}  |  feasible: {out.get('weekend_feasible')}",
                  f"- Suggested bid: {out.get('suggested_bid')}", *[f"- Risk: {x}" for x in out.get("risk_notes") or []], ""]
    else:
        lines += ["## Pricing", f"- Hourly: ask about ${fc['hourly_rate_usd']}/hr." +
                  (f" Average bid so far: {row['avg_bid']}." if row["avg_bid"] else ""), ""]
    lines += ["## Before you send", "- Check your employment contract allows side work (moonlighting clause).",
              "- Keep all talk and payment on the platform; never pay a client or move to WhatsApp/Telegram.",
              "- Agree on weekend-only delivery and milestones before starting."]
    (folder / "proposal.md").write_text("\n".join(lines), encoding="utf-8")
    from rich.panel import Panel
    ui.console.print(Panel(proposal, title="Proposal", border_style=ui.ACCENT, padding=(0, 1)))
    if out:
        ui.info(f"Suggested bid: {out.get('suggested_bid')}  ·  weekends needed: {out.get('weekends_needed')}")
        for x in out.get("risk_notes") or []:
            ui.warn(x)
    ui.ok("Proposal copied to clipboard" if system.copy_to_clipboard(proposal) else "Proposal saved")
    ui.ok(f"Saved {ui.link((folder / 'proposal.md').as_uri(), str(folder / 'proposal.md'))}")
    return folder


def open_searches(cfg) -> None:
    term = urllib.parse.quote_plus(cfg["freelance"].get("search_term", "developer"))
    for name, url in cfg["freelance"].get("open_searches", {}).items():
        url = url.replace("{q}", term)
        ui.info(f"Opening {name}: {ui.link(url)}")
        webbrowser.open(url)
        time.sleep(0.5)


# ------------------------------------------------------------------ Fiverr
def default_fiverr(cfg: dict, resume: dict) -> list[dict]:
    """Three starter gigs built from the resume's own skills (used when profile.yaml has no fiverr_gigs)."""
    primary = (cfg["freelance"].get("primary") or [resume.get("title") or "software"])[0]
    p = primary.title() if primary.islower() else primary
    rows = [r for r in (resume.get("skills") or []) if isinstance(r, (list, tuple)) and len(r) > 1]

    def row_like(*words):
        for r in rows:
            if any(w in r[0].lower() for w in words):
                return r
        return rows[min(len(rows) - 1, 1)] if rows else ["Skills", p]
    integ, tools = row_like("integration", "framework", "backend", "api"), row_like("devops", "tool", "cloud")
    first = lambda r, n=3: ", ".join([x.strip() for x in re.split(r"[,·]", r[1]) if x.strip()][:n])  # noqa: E731
    return [
        {"title": f"I will fix bugs and add features to your {p} project", "tags": [p, "Bug fix", "Feature"],
         "pitch": f"Something broken, slow or missing in your {p} project? I'll fix it over the weekend.",
         "packages": [["Basic", "1 bug fix or small change", 15, 2], ["Standard", "Up to 3 fixes or 1 small feature", 45, 3],
                      ["Premium", "A complete feature, tested", 110, 5]]},
        {"title": f"I will integrate {first(integ, 2)} in your project", "tags": [x.strip() for x in re.split(r"[,·]", integ[1])][:5],
         "pitch": f"Need {first(integ)} set up properly? I'll integrate and test it.",
         "packages": [["Basic", "One integration", 30, 3], ["Standard", "One integration, end to end", 70, 4],
                      ["Premium", "Several integrations, tested", 140, 7]]},
        {"title": f"I will set up {first(tools, 2)} for your project", "tags": [x.strip() for x in re.split(r"[,·]", tools[1])][:5],
         "pitch": f"I'll set up {first(tools)} so your project builds and ships reliably.",
         "packages": [["Basic", "Review and quick fixes", 25, 2], ["Standard", "Full setup", 70, 4],
                      ["Premium", "Setup + documentation + handover", 150, 7]]},
    ]


def fiverr_drafts(cfg) -> Path:
    prof = cfg["_profile"]
    resume = json.loads(prof.resume.read_text(encoding="utf-8"))
    gigs = cfg["freelance"].get("fiverr_gigs") or default_fiverr(cfg, resume)
    out = [f"# Fiverr gig drafts for {resume.get('name', '')}", "",
           "Fiverr has no job board for sellers: buyers search for gigs. Create these gigs once, and you get orders",
           "and Briefs in your seller dashboard. Delivery days assume you work on weekends only.",
           "Start prices low to get the first reviews, then raise them. Check your employment contract allows side work.", ""]
    about = templates.fill(cfg["freelance"].get("fiverr_about", "I'm {pitch}"), cfg, resume)
    for g in gigs:
        out += [f"## {g['title']}", f"Tags: {', '.join(g.get('tags', []))}", "", "**Description**", "",
                templates.fill(g.get("pitch", ""), cfg, resume), "", about, "",
                "- Clean, readable work that follows your project's structure", "- Tested before delivery",
                "- Weekend delivery with an update at the end of each day", "",
                "Please message me before ordering with your repo or screenshots so I can confirm scope.", "",
                "| Package | What's included | Price (USD) | Delivery |", "|---|---|---|---|",
                *[f"| {n} | {w} | ${p} | {d} days |" for n, w, p, d in g.get("packages", [])], ""]
    path = prof.out / "gigs" / "fiverr_gigs.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out), encoding="utf-8")
    return path
