# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Share wizard: pick a profile, what to include and the formats; preview; build the files."""
from __future__ import annotations

from jobhunter.core import config, db, files, storage, system
from jobhunter.features import jobs as jobs_feature
from jobhunter.interface import ui
from jobhunter.services import share
from jobhunter.services.share import ShareOptions


def show_result(r: share.ShareResult, copy_text: bool = True) -> None:
    ui.ok(f"Shared {r.jobs} jobs" + (f" and {r.gigs} gigs" if r.gigs else "") + f" → {r.folder}")
    for f in r.files:
        ui.console.print(f"  • {f.name}")
    if r.zip_path:
        ui.info(f"Everything in one zip: {r.zip_path} ({files.human(files.size_of(r.zip_path))})")
    if copy_text and r.text and system.copy_to_clipboard(r.text):
        ui.ok("Short text summary copied to the clipboard (paste it into WhatsApp or email).")
    ui.info("Nothing was sent. Pass the files on yourself (email, WhatsApp, USB).")


def share_flow(profile: str | None = None) -> share.ShareResult | None:
    from jobhunter.interface.menus.profiles import choose
    profile = profile or choose("Share whose matches?")
    if not profile:
        return None
    cfg = config.load(storage.Profile(profile))
    ui.title(f"Share · {profile}", "Choose what to include and the formats; you'll see a preview first")
    what = ui.checkbox("Include (Space to tick)", [
        ui.Choice("Matched jobs", "jobs", checked=True),
        ui.Choice("Weekend freelance gigs", "gigs"),
        ui.Choice("Their resume (PDF + HTML)", "resume", checked=True),
        ui.Choice("Tailored resume + cover letter already made for a job", "packs", checked=True)])
    if not what:
        return None
    o = ShareOptions(profile=profile, gigs="gigs" in what, resume="resume" in what, packs="packs" in what)
    if "jobs" in what:
        how = ui.select("Which jobs?", [ui.Choice("Best matches automatically", "auto"),
                                        ui.Choice("Tick them myself", "pick")])
        if how == ui.BACK:
            return None
        if how == "pick":
            con = db.connect(cfg["_profile"])
            rows = jobs_feature.query(con, cfg, None, min_score=cfg["filters"]["min_score"], limit=80)
            rows = [r for r in rows if r["status"] in ("new", "later", "applied")]
            if not rows:
                ui.warn("No matching jobs. Find jobs first.")
                return None
            ids = ui.checkbox("Tick jobs to share", [ui.Choice(f"{r['score']:>3}  {db.cut(r['title'], 40):<40} "
                                                               f"{db.cut(r['company'], 22)}", r["id"]) for r in rows])
            if not ids:
                return None
            o.job_ids = ids
        else:
            n = ui.text("How many (best first)?", "20")
            if n is None:
                return None
            o.limit = int(n) if n.strip().isdigit() else 20
            d = ui.select("Posted / found within", [ui.Choice("Any time", 0), ui.Choice("Last 3 days", 3),
                                                     ui.Choice("Last 7 days", 7), ui.Choice("Last 14 days", 14)])
            o.days = None if d in (0, ui.BACK) else d
    else:
        o.limit = 0
    fmts = ui.checkbox("Formats", [
        ui.Choice("Web page (.html): opens on any phone or computer", "html", checked=True),
        ui.Choice("Short text for WhatsApp / email (.txt + clipboard)", "text", checked=True),
        ui.Choice("PDF list (for printing or email)", "pdf"),
        ui.Choice("Import pack (.jhshare) for someone who has Job Hunter", "pack")])
    if not fmts:
        return None
    o.formats = tuple(fmts)
    o.include_private = ui.confirm("Include salary expectations, current pay and notice period?", default=False)

    jobs_sel = share.select_jobs(cfg, o) if "jobs" in what else []
    gigs_sel = share.select_gigs(cfg, o)
    t = ui.table("Preview", "")
    t.add_row("Jobs", str(len(jobs_sel)) + (f" (best: {jobs_sel[0]['title']} at {jobs_sel[0]['company']})" if jobs_sel else ""))
    t.add_row("Gigs", str(len(gigs_sel)))
    t.add_row("Resume", "yes" if o.resume else "no")
    t.add_row("Prepared application files", "yes, when they exist" if o.packs else "no")
    t.add_row("Salary / notice period", "included" if o.include_private else "left out")
    t.add_row("Never included", "saved logins, API keys, AI logs, private notes, answer sheets")
    t.add_row("Formats", ", ".join(o.formats))
    ui.console.print(t)
    if not jobs_sel and not gigs_sel and not o.resume:
        ui.warn("Nothing to share with these choices.")
        return None
    if not ui.confirm("Create the share files?", True):
        return None
    try:
        with ui.console.status("Building…"):
            r = share.build(o)
    except share.ShareError as e:
        ui.err(str(e))
        return None
    show_result(r)
    if ui.confirm("Open the folder?", True):
        system.open_path(r.folder)
    return r
