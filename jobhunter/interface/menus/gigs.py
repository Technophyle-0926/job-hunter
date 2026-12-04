# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Weekend freelance gigs menu."""
from __future__ import annotations

import webbrowser

from jobhunter.core import db
from jobhunter.features import gigs
from jobhunter.interface import ui


# ------------------------------------------------------------------ gigs
def review_gigs(cfg, rows=None, limit: int = 20):
    con = db.connect(cfg["_profile"])
    rows = rows if rows is not None else gigs.query(con, cfg, "new", limit=limit)
    if not rows:
        ui.info("No new gigs. Search for weekend gigs first.")
        return
    for i, r in enumerate(rows, 1):
        r = gigs.get(con, r["id"])
        while True:
            ui.console.print()
            ui.console.print(gigs.gig_card(r))
            a = ui.select(f"Gig {i} of {len(rows)}", [
                ui.Choice("Write a proposal (copied to clipboard)", "propose"),
                ui.Choice("Open the gig in the browser", "open"),
                ui.Choice("Save for later", "later"),
                ui.Choice("Not interested (skip)", "skipped"),
                ui.Choice("Next →", "next"),
                ui.Choice("Stop reviewing", "stop")], hint="↑↓ · Enter · Esc stop")
            if a == "open":
                webbrowser.open(r["url"])
                continue
            if a == "propose":
                gigs.propose(cfg, r)
                if ui.confirm("Open the gig to paste it?", True):
                    webbrowser.open(r["url"])
                if ui.confirm("Mark as proposed?", True):
                    gigs.set_status(con, r["id"], "proposed")
            elif a in ("later", "skipped"):
                gigs.set_status(con, r["id"], a)
            elif a in ("stop", ui.BACK):
                return
            break


def gigs_menu(cfg):
    sat, sun = gigs.next_weekend()
    while True:
        con = db.connect(cfg["_profile"])
        n_new = len(gigs.query(con, cfg, "new", limit=999))
        a = ui.select(f"Weekend freelance (next: {sat:%a %d %b} – {sun:%a %d %b})", [
            ui.Choice("Find weekend gigs (Freelancer.com, Remotive)", "fetch"),
            ui.Choice(f"Review gigs one by one ({n_new})", "review"),
            ui.Choice("List gigs", "list"),
            ui.Choice("Open Upwork / Fiverr / Freelancer searches", "open"),
            ui.Choice("Draft my Fiverr gig listings", "fiverr"),
            ui.Choice("Update a gig (won / lost / …)", "mark"),
            ui.Choice("Re-score", "rescore"),
            ui.Choice("← Back", ui.BACK)])
        if a == ui.BACK:
            return
        if a == "fetch":
            new, found = gigs.fetch(cfg)
            ui.ok(f"{new} new matching gigs from {found} listings.")
        elif a == "review":
            review_gigs(cfg)
        elif a == "list":
            rows = gigs.query(con, cfg, None, limit=60)
            ui.console.print(gigs.gigs_table(rows)) if rows else ui.info("No gigs yet.")
        elif a == "open":
            gigs.open_searches(cfg)
        elif a == "fiverr":
            p = gigs.fiverr_drafts(cfg)
            ui.ok(f"Drafts: {p}")
        elif a == "mark":
            rows = gigs.query(con, cfg, None, limit=60)
            gid = ui.select("Which gig?", [ui.Choice(f"G{r['id']} {db.cut(r['title'], 50)} ({r['status']})", r["id"]) for r in rows]
                            + [ui.Choice("← Back", ui.BACK)]) if rows else ui.BACK
            if gid != ui.BACK:
                st = ui.select("New status", [ui.Choice(x, x) for x in db.GIG_STATUSES if x != "filtered"])
                if st != ui.BACK:
                    gigs.set_status(con, gid, st)
        elif a == "rescore":
            ui.ok(f"Re-scored {gigs.rescore(cfg)} gigs.")
