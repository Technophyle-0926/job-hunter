# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Jobs menu: find, review one by one, tick several, track applications."""
from __future__ import annotations

import webbrowser

from jobhunter.core import db
from jobhunter.features import jobs
from jobhunter.interface import ui
from jobhunter.interface.menus.common import SITES


# ------------------------------------------------------------------ jobs
def fetch_jobs(cfg, sites=None):
    new, scanned = jobs.fetch(cfg, sites)
    ui.ok(f"{new} new matching jobs from {scanned} listings.")
    return new


def review_jobs(cfg, rows=None, limit: int = 20):
    con = db.connect(cfg["_profile"])
    rows = rows if rows is not None else jobs.query(con, cfg, "new", limit=limit)
    if not rows:
        ui.info("Nothing new to review. Find jobs first, or lower filters.min_score in Settings.")
        return
    for i, r in enumerate(rows, 1):
        r = jobs.get(con, r["id"])
        while True:
            ui.console.print()
            ui.console.print(jobs.job_card(r))
            a = ui.select(f"Job {i} of {len(rows)}", [
                ui.Choice("Apply (tailored resume + cover letter + form autofill)", "apply"),
                ui.Choice("Open the posting in the browser", "open"),
                ui.Choice("Read the full description", "desc"),
                ui.Choice("Save for later", "later"),
                ui.Choice("Not interested (skip)", "skipped"),
                ui.Choice("Next →", "next"),
                ui.Choice("Stop reviewing", "stop")], hint="↑↓ · Enter · Esc stop")
            if a == "open":
                webbrowser.open(r["url"])
                continue
            if a == "desc":
                ui.console.print(r["description"] or "(no description)")
                ui.pause()
                continue
            if a == "apply":
                jobs.apply(cfg, con, r)
            elif a in ("later", "skipped"):
                jobs.set_status(con, r["id"], a)
                ui.ok(f"Marked {a}.")
            elif a in ("stop", ui.BACK):
                return
            break


def pick_jobs(cfg, status="new"):
    con = db.connect(cfg["_profile"])
    rows = jobs.query(con, cfg, status, limit=60)
    if not rows:
        ui.info(f"No jobs with status '{status}'.")
        return
    ui.console.print(jobs.jobs_table(rows))
    picked = ui.checkbox("Tick jobs (Space), then Enter", [
        ui.Choice(f"{r['score']:>3}  {db.cut(r['title'], 40):<40} {db.cut(r['company'], 22)}", r["id"]) for r in rows])
    if not picked:
        return
    a = ui.select(f"{len(picked)} job(s) ticked. Do what?", [
        ui.Choice("Review them one by one", "review"), ui.Choice("Apply to each", "apply"),
        ui.Choice("Open them in the browser", "open"), ui.Choice("Save for later", "later"),
        ui.Choice("Not interested (skip)", "skipped"), ui.Choice("Mark as applied", "applied"), ui.Choice("← Back", ui.BACK)])
    chosen = [jobs.get(con, i) for i in picked]
    if a == "review":
        review_jobs(cfg, chosen)
    elif a == "apply":
        for r in chosen:
            jobs.apply(cfg, con, r)
    elif a == "open":
        for r in chosen:
            webbrowser.open(r["url"])
    elif a in ("later", "skipped", "applied"):
        for r in chosen:
            jobs.set_status(con, r["id"], a)
        ui.ok(f"Marked {len(chosen)} job(s) {a}.")


def tracker(cfg):
    con = db.connect(cfg["_profile"])
    while True:
        counts = dict(con.execute("SELECT status, COUNT(*) FROM jobs GROUP BY status").fetchall())
        due = jobs.followups(con)
        choices = [ui.Choice(f"{s:<10} {counts.get(s, 0)}", s) for s in db.JOB_STATUSES if s not in ("new", "filtered")]
        if due:
            choices.insert(0, ui.Choice(f"Follow up: {len(due)} applied 7+ days ago with no update", "follow"))
        choices.append(ui.Choice("← Back", ui.BACK))
        s = ui.select("Applications", choices)
        if s == ui.BACK:
            return
        rows = due if s == "follow" else jobs.query(con, cfg, s, min_score=-999, limit=200)
        if not rows:
            ui.info("None.")
            continue
        ui.console.print(jobs.jobs_table(rows))
        jid = ui.select("Update one?", [ui.Choice(f"#{r['id']} {db.cut(r['title'], 40)} · {db.cut(r['company'], 24)}", r["id"])
                                         for r in rows] + [ui.Choice("← Back", ui.BACK)])
        if jid == ui.BACK:
            continue
        st = ui.select("New status", [ui.Choice(x, x) for x in db.JOB_STATUSES if x != "filtered"])
        if st != ui.BACK:
            note = ui.text("Note (optional)")
            jobs.set_status(con, jid, st, note or None)
            ui.ok(f"#{jid} → {st}")


def stats(cfg):
    con = db.connect(cfg["_profile"])
    t = ui.table("Status", ("Jobs", {"justify": "right"}), ("Gigs", {"justify": "right"}))
    j = dict(con.execute("SELECT status, COUNT(*) FROM jobs GROUP BY status").fetchall())
    g = dict(con.execute("SELECT status, COUNT(*) FROM gigs GROUP BY status").fetchall())
    for s in dict.fromkeys(db.JOB_STATUSES + db.GIG_STATUSES):
        t.add_row(s, str(j.get(s, "")), str(g.get(s, "")))
    ui.console.print(t)


def jobs_menu(cfg):
    while True:
        con = db.connect(cfg["_profile"])
        n_new = len(jobs.query(con, cfg, "new", limit=999))
        a = ui.select("Jobs", [
            ui.Choice("Find new jobs", "fetch"),
            ui.Choice(f"Review new jobs one by one ({n_new})", "review"),
            ui.Choice("Pick from a list (tick several)", "pick"),
            ui.Choice("Saved for later", "later"),
            ui.Choice("My applications & follow-ups", "track"),
            ui.Choice("Open the HTML report", "report"),
            ui.Choice("Re-score after changing settings", "rescore"),
            ui.Choice("← Back", ui.BACK)])
        if a == ui.BACK:
            return
        if a == "fetch":
            sites = ui.checkbox("Which job boards?", [ui.Choice(s, s, checked=s in cfg["search"]["sites"]) for s in SITES])
            if sites:
                fetch_jobs(cfg, sites)
        elif a == "review":
            review_jobs(cfg)
        elif a == "pick":
            pick_jobs(cfg)
        elif a == "later":
            pick_jobs(cfg, "later")
        elif a == "track":
            tracker(cfg)
        elif a == "report":
            p = jobs.report(cfg)
            ui.ok(f"Report: {p}")
            webbrowser.open(p.as_uri())
        elif a == "rescore":
            ui.ok(f"Re-scored {jobs.rescore(cfg)} jobs.")
