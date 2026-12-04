# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""`jh` command line. Run `jh` alone for the arrow-key menu, or `jh COMMAND --help` for any command.

Thin layer: each command parses options and calls a menu flow or a service.
"""
from __future__ import annotations

import os
import sys
import webbrowser
from pathlib import Path
from typing import Optional

import typer

from jobhunter import CREDIT, __version__
from jobhunter.core import config, db, storage
from jobhunter.interface import confirm, ui

app = typer.Typer(help="Job Hunter: find jobs and weekend gigs, tailor your resume, apply semi-automatically.\n\n"
                       "Run `jh` with no command for the interactive menu.",
                  no_args_is_help=False, add_completion=False, rich_markup_mode="rich")
jobs_app = typer.Typer(help="Find, review and apply to jobs.", no_args_is_help=True)
gigs_app = typer.Typer(help="Weekend freelance gigs.", no_args_is_help=True)
resume_app = typer.Typer(help="Convert, build and check resumes.", no_args_is_help=True)
profile_app = typer.Typer(help="Create, switch, rename, export and delete profiles.", no_args_is_help=True)
data_app = typer.Typer(help="Where your data lives (portable mode).", no_args_is_help=True)
share_app = typer.Typer(help="Share matches with someone (web page, text, PDF or import pack).",
                        invoke_without_command=True)
for sub, name in ((jobs_app, "jobs"), (gigs_app, "gigs"), (resume_app, "resume"), (profile_app, "profile"),
                  (data_app, "data"), (share_app, "share")):
    app.add_typer(sub, name=name)


def _cfg() -> dict:
    try:
        return config.load()
    except (config.ConfigError, storage.DataNotConnected) as e:
        ui.err(str(e))
        raise typer.Exit(1)


def _fail(msg: str) -> None:
    ui.err(msg)
    raise typer.Exit(1)


@app.callback(invoke_without_command=True)
def root(ctx: typer.Context,
         profile: Optional[str] = typer.Option(None, "--profile", "-p", help="Use this profile for this run only."),
         version: bool = typer.Option(False, "--version", help="Show the version.")):
    if version:
        ui.console.print(f"Job Hunter {__version__}\n{CREDIT}. Personal use only; see LICENSE.")
        raise typer.Exit()
    if profile:
        if not storage.Profile(profile).exists():
            _fail(f"No profile '{profile}'. Profiles: {', '.join(storage.list_profiles()) or 'none'}")
        os.environ[storage.ENV_PROFILE] = profile
    if ctx.invoked_subcommand is None:
        if ui.interactive():
            from jobhunter.interface.menus import main_menu
            main_menu()
        else:
            ui.console.print(ctx.get_help())


# ------------------------------------------------------------------ jobs
@jobs_app.command("fetch")
def jobs_fetch(sites: Optional[str] = typer.Option(None, help="Comma list, e.g. naukri,linkedin"),
               quiet: bool = typer.Option(False, help="For scheduled runs.")):
    """Search the job boards and save new matching jobs."""
    from jobhunter.interface.menus.jobs import fetch_jobs
    fetch_jobs(_cfg(), sites.split(",") if sites else None)


@jobs_app.command("review")
def jobs_review(n: int = typer.Option(20, "-n", help="How many.")):
    """Go through new jobs one by one."""
    from jobhunter.interface.menus.jobs import review_jobs
    review_jobs(_cfg(), limit=n)


@jobs_app.command("pick")
def jobs_pick(status: str = typer.Option("new")):
    """Tick several jobs from a list, then act on all of them."""
    from jobhunter.interface.menus.jobs import pick_jobs
    pick_jobs(_cfg(), status)


@jobs_app.command("list")
def jobs_list(n: int = typer.Option(30, "-n"), status: str = typer.Option("new", help="|".join(db.JOB_STATUSES)),
              all_: bool = typer.Option(False, "--all", help="Every status.")):
    """Show a table of jobs."""
    from jobhunter.features import jobs
    cfg = _cfg()
    rows = jobs.query(db.connect(cfg["_profile"]), cfg, None if all_ else status, min_score=0 if all_ else None, limit=n)
    ui.console.print(jobs.jobs_table(rows)) if rows else ui.info("No jobs. Run `jh jobs fetch` first.")


@jobs_app.command("apply")
def jobs_apply(job_id: int):
    """Tailored resume + cover letter + open the form with autofill."""
    from jobhunter.features import jobs
    cfg = _cfg()
    con = db.connect(cfg["_profile"])
    row = jobs.get(con, job_id)
    if not row:
        _fail(f"No job #{job_id}.")
    jobs.apply(cfg, con, row)


@jobs_app.command("mark")
def jobs_mark(job_id: int, status: str = typer.Argument(..., help="|".join(db.JOB_STATUSES[:-1])),
              note: Optional[str] = typer.Option(None)):
    """Change a job's status (applied, interview, offer, rejected, …)."""
    from jobhunter.features import jobs
    if status not in db.JOB_STATUSES:
        _fail(f"Status must be one of: {', '.join(db.JOB_STATUSES)}")
    cfg = _cfg()
    jobs.set_status(db.connect(cfg["_profile"]), job_id, status, note)
    ui.ok(f"#{job_id} → {status}")


@jobs_app.command("track")
def jobs_track():
    """Your applications and follow-ups."""
    from jobhunter.interface.menus.jobs import tracker
    tracker(_cfg())


@jobs_app.command("report")
def jobs_report(open_: bool = typer.Option(True, "--open/--no-open")):
    """HTML report of all matching jobs."""
    from jobhunter.features import jobs
    p = jobs.report(_cfg())
    ui.ok(str(p))
    if open_:
        webbrowser.open(p.as_uri())


@jobs_app.command("rescore")
def jobs_rescore():
    """Re-score saved jobs after changing settings."""
    from jobhunter.features import jobs
    ui.ok(f"Re-scored {jobs.rescore(_cfg())} jobs.")


# ------------------------------------------------------------------ gigs
@gigs_app.command("fetch")
def gigs_fetch(quiet: bool = typer.Option(False, help="For scheduled runs.")):
    """Find weekend-sized freelance gigs (Freelancer.com, Remotive)."""
    from jobhunter.features import gigs
    new, found = gigs.fetch(_cfg())
    ui.ok(f"{new} new matching gigs from {found} listings.")


@gigs_app.command("review")
def gigs_review(n: int = typer.Option(20, "-n")):
    """Go through new gigs one by one."""
    from jobhunter.interface.menus.gigs import review_gigs
    review_gigs(_cfg(), limit=n)


@gigs_app.command("list")
def gigs_list(n: int = typer.Option(40, "-n"), status: Optional[str] = typer.Option(None)):
    """Show a table of gigs."""
    from jobhunter.features import gigs
    cfg = _cfg()
    rows = gigs.query(db.connect(cfg["_profile"]), cfg, status, limit=n)
    ui.console.print(gigs.gigs_table(rows)) if rows else ui.info("No gigs. Run `jh gigs fetch` first.")


@gigs_app.command("propose")
def gigs_propose(gig_id: str = typer.Argument(..., help="Gig ID, e.g. 12 or G12")):
    """Write a proposal for a gig (copied to the clipboard)."""
    from jobhunter.features import gigs
    cfg = _cfg()
    row = gigs.get(db.connect(cfg["_profile"]), int(gig_id.lstrip("Gg")))
    if not row:
        _fail(f"No gig {gig_id}.")
    gigs.propose(cfg, row)


@gigs_app.command("mark")
def gigs_mark(gig_id: str, status: str = typer.Argument(..., help="|".join(db.GIG_STATUSES[:-1]))):
    """Change a gig's status (proposed, won, lost, …)."""
    from jobhunter.features import gigs
    if status not in db.GIG_STATUSES:
        _fail(f"Status must be one of: {', '.join(db.GIG_STATUSES)}")
    cfg = _cfg()
    gigs.set_status(db.connect(cfg["_profile"]), int(gig_id.lstrip("Gg")), status)
    ui.ok(f"G{gig_id.lstrip('Gg')} → {status}")


@gigs_app.command("open")
def gigs_open():
    """Open saved searches on Upwork, Fiverr, Freelancer and others."""
    from jobhunter.features import gigs
    gigs.open_searches(_cfg())


@gigs_app.command("fiverr")
def gigs_fiverr():
    """Draft your Fiverr gig listings."""
    from jobhunter.features import gigs
    ui.ok(str(gigs.fiverr_drafts(_cfg())))


@gigs_app.command("rescore")
def gigs_rescore():
    """Re-score saved gigs."""
    from jobhunter.features import gigs
    ui.ok(f"Re-scored {gigs.rescore(_cfg())} gigs.")


# ------------------------------------------------------------------ resume
@resume_app.command("convert")
def resume_convert(file: Path = typer.Argument(..., help="PDF, DOCX, TXT, MD or resume JSON"),
                   name: Optional[str] = typer.Option(None, help="Profile name to save into."),
                   ai_: Optional[bool] = typer.Option(None, "--ai/--no-ai", help="Force AI tidy-up on or off (default: use one if found)."),
                   yes: bool = typer.Option(False, "--yes", "-y", help="No questions; accept the parsed result."),
                   pages: int = typer.Option(1, help="Maximum pages (1 or 2).")):
    """Convert any resume into resume.json + the standard ATS-friendly PDF and HTML."""
    from jobhunter.interface.menus.resume import convert_flow
    if not convert_flow(file, name=name, use_ai=ai_, yes=yes, pages=max(1, min(pages, 2))):
        raise typer.Exit(1)


@resume_app.command("build")
def resume_build(pages: int = typer.Option(1), open_: bool = typer.Option(False, "--open/--no-open")):
    """Rebuild the active profile's PDF + HTML from resume.json."""
    from jobhunter.interface.menus.resume import build_my_resume
    if not build_my_resume(pages=pages, open_after=open_):
        raise typer.Exit(1)


@resume_app.command("edit")
def resume_edit():
    """Edit the active profile's resume section by section."""
    from jobhunter.interface.menus.resume import edit_my_resume
    edit_my_resume()


@resume_app.command("check")
def resume_check(pdf: Path, pages: int = typer.Option(1)):
    """ATS check: can resume software read this PDF back?"""
    import json

    from jobhunter.features.resume import ats, schema
    prof = storage.active()
    r = schema.normalize(json.loads(prof.resume.read_text(encoding="utf-8"))) if prof and prof.resume.exists() \
        else schema.normalize({})
    results = ats.check(pdf, r, pages)
    for okk, m in results:
        (ui.ok if okk else ui.warn)(m)
    if not all(okk for okk, _ in results):
        raise typer.Exit(1)


# ------------------------------------------------------------------ profiles
@profile_app.command("list")
def profile_list():
    """All profiles with jobs, applications and size (● = active)."""
    from jobhunter.interface.menus.profiles import profiles_table
    profiles_table()


@profile_app.command("use")
def profile_use(name: str):
    """Make NAME the active profile."""
    from jobhunter.services import profiles
    try:
        profiles.use(name)
    except profiles.ProfileError as e:
        _fail(str(e))
    ui.ok(f"Now using '{name}'.")


@profile_app.command("show")
def profile_show(name: Optional[str] = typer.Argument(None)):
    """Main settings of a profile (default: the active one)."""
    from jobhunter.services import profiles
    if name:
        os.environ[storage.ENV_PROFILE] = name
    cfg = _cfg()
    p = cfg["_profile"]
    ui.console.print(f"[b]{p.name}[/b]  {p.dir}" + (f"  [{t}]" if (t := profiles.get_tag(p.name)) else ""))
    for k in ("experience_start", "years_experience", "current_company", "notice_period_days", "expected_ctc_lpa"):
        ui.console.print(f"  {k:<20} {cfg['profile'].get(k)}")
    ui.console.print(f"  {'main skill':<20} {', '.join(cfg.get('targets', {}).get('primary', []))}")
    ui.console.print(f"  {'search':<20} {', '.join(cfg['search']['queries'])} · {', '.join(cfg['search']['locations'])}")


@profile_app.command("new")
def profile_new(file: Path, name: Optional[str] = typer.Option(None)):
    """New profile from a resume file (same as `jh resume convert`)."""
    from jobhunter.interface.menus.resume import convert_flow
    if not convert_flow(file, name=name):
        raise typer.Exit(1)


@profile_app.command("blank")
def profile_blank():
    """New profile from a short form (fill in the resume later)."""
    from jobhunter.interface.menus.profiles import new_blank_flow
    new_blank_flow()


@profile_app.command("copy")
def profile_copy(src: str, dst: str, history: bool = typer.Option(False, help="Copy jobs and gigs too."),
                 logins: bool = typer.Option(False, help="Copy saved website logins too.")):
    """Duplicate a profile (e.g. the same person targeting different roles)."""
    from jobhunter.services import profiles
    try:
        p = profiles.copy(src, dst, history=history, logins=logins)
    except profiles.ProfileError as e:
        _fail(str(e))
    ui.ok(f"Created '{p.name}'.")


@profile_app.command("rename")
def profile_rename(old: str, new: str):
    """Rename a profile (a backup is kept)."""
    from jobhunter.services import profiles
    try:
        p = profiles.rename(old, new)
    except (profiles.ProfileError, OSError) as e:
        _fail(str(e))
    ui.ok(f"Renamed '{old}' to '{p.name}'.")


@profile_app.command("tag")
def profile_tag(name: str, tag: str = typer.Argument("", help="Short note, e.g. 'Flutter roles'. Empty clears it.")):
    """Set a short tag shown in profile lists."""
    from jobhunter.services import profiles
    try:
        profiles.set_tag(name, tag)
    except profiles.ProfileError as e:
        _fail(str(e))
    ui.ok("Saved.")


@profile_app.command("delete")
def profile_delete(name: str, no_backup: bool = typer.Option(False, "--no-backup"),
                   confirm_name: Optional[str] = typer.Option(None, "--confirm",
                                                              help="For scripts: repeat the profile name.")):
    """Delete a profile (asks you to type its name; a backup is made unless --no-backup)."""
    if ui.interactive() and confirm_name is None:
        from jobhunter.interface.menus.profiles import delete_flow
        if not delete_flow(name):
            raise typer.Exit(1)
        return
    if confirm_name != name:
        _fail(f"Not deleted. To delete without prompts, add --confirm {name}")
    from jobhunter.services import profiles
    try:
        z = profiles.delete(name, make_backup=not no_backup)
    except profiles.ProfileError as e:
        _fail(str(e))
    ui.ok(f"Deleted '{name}'." + (f" Backup: {z}" if z else ""))


@profile_app.command("export")
def profile_export(name: str, to: Path = typer.Option(Path.home() / "Downloads", help="Folder for the zip."),
                   history: bool = typer.Option(True, "--history/--no-history"),
                   logins: bool = typer.Option(False, help="Include saved website logins.")):
    """Export a profile to a zip (to move it to another computer)."""
    from jobhunter.services import profiles
    try:
        z = profiles.export(name, to, history=history, logins=logins)
    except profiles.ProfileError as e:
        _fail(str(e))
    ui.ok(f"Exported: {z}")
    ui.warn("This zip holds personal data. Delete it once it's copied where it needs to go.")


@profile_app.command("import")
def profile_import(file: Path = typer.Argument(..., help="A profile zip, a .jhshare pack, or a v1 job-hunter folder"),
                   name: Optional[str] = typer.Option(None)):
    """Import a profile export, a share pack, or a v1 setup."""
    from jobhunter.services import profiles, share
    try:
        if file.is_dir():
            p = profiles.import_v1(file, name or "")
        elif file.suffix == share.PACK_SUFFIX:
            r = share.import_pack(file, name=name or "")
            p = r.profile
            ui.info(f"{r.jobs_added} jobs and {r.gigs_added} gigs added.")
        else:
            p = profiles.import_zip(file, name or "")
    except (profiles.ProfileError, share.ShareError, ValueError) as e:
        _fail(str(e))
    ui.ok(f"Imported as '{p.name}'. Switch with `jh profile use {p.name}`.")


@profile_app.command("import-v1")
def profile_import_v1(folder: Path, name: Optional[str] = typer.Option(None)):
    """Copy a v1 job-hunter setup (resume, settings, jobs database) into a profile."""
    profile_import(folder, name)


@profile_app.command("help-someone")
def profile_help_someone():
    """Guided: their resume → search → share → remove their data."""
    from jobhunter.interface.menus.profiles import help_someone_flow
    help_someone_flow()


# ------------------------------------------------------------------ share
@share_app.callback()
def share_cmd(ctx: typer.Context,
              profile: Optional[str] = typer.Option(None, "--profile", "-p", help="Whose matches (default: active)."),
              top: Optional[int] = typer.Option(None, help="Best N jobs (no questions asked)."),
              ids: Optional[str] = typer.Option(None, help="Exact job IDs, e.g. 12,40,41."),
              days: Optional[int] = typer.Option(None, help="Only jobs found in the last N days."),
              gigs: bool = typer.Option(False, help="Include weekend gigs."),
              resume: bool = typer.Option(True, "--resume/--no-resume"),
              packs: bool = typer.Option(True, "--packs/--no-packs", help="Tailored files already made for a job."),
              fmt: str = typer.Option("html,text", "--format", help="Any of html,text,pdf,pack."),
              private: bool = typer.Option(False, help="Include salary expectations and notice period."),
              copy: bool = typer.Option(True, "--copy/--no-copy", help="Copy the text summary to the clipboard.")):
    """Share matches as a web page, text, PDF or import pack. With no options it asks step by step."""
    if ctx.invoked_subcommand:
        return
    from jobhunter.interface.menus.share import share_flow, show_result
    from jobhunter.services import share
    name = profile or storage.active_name()
    if not name:
        _fail("No profile. Choose one with -p NAME.")
    if top is None and ids is None and ui.interactive():
        share_flow(name)
        return
    o = share.ShareOptions(profile=name, limit=top or 20, days=days, gigs=gigs, resume=resume, packs=packs,
                           formats=tuple(f.strip() for f in fmt.split(",") if f.strip()), include_private=private,
                           job_ids=[int(x) for x in ids.split(",")] if ids else None)
    try:
        r = share.build(o)
    except share.ShareError as e:
        _fail(str(e))
    show_result(r, copy_text=copy)


@share_app.command("import")
def share_import(file: Path, into: Optional[str] = typer.Option(None, help="Merge into this existing profile."),
                 name: Optional[str] = typer.Option(None, help="Name for the new profile.")):
    """Import a .jhshare pack someone made for you."""
    from jobhunter.services import share
    try:
        r = share.import_pack(file, into=into, name=name or "")
    except (share.ShareError, ValueError) as e:
        _fail(str(e))
    ui.ok(f"{'Created' if r.created else 'Updated'} profile '{r.profile.name}': {r.jobs_added} jobs, {r.gigs_added} gigs.")
    ui.info(f"Next: `jh -p {r.profile.name} jobs review`")


# ------------------------------------------------------------------ privacy & data
@app.command()
def privacy():
    """List everything Job Hunter stores on this computer."""
    from jobhunter.interface.menus.privacy import show_inventory
    show_inventory()


@data_app.command("where")
def data_where():
    """Show where your data lives."""
    from jobhunter.services import portable
    root, is_portable, connected = portable.status()
    ui.info(f"{root}" + (" (portable" + ("" if connected else ", NOT connected") + ")" if is_portable else ""))


@data_app.command("export")
def data_export(to: Path = typer.Option(Path.home() / "Desktop", "--to", help="Folder for the file."),
                keys: bool = typer.Option(False, "--keys", help="Also include API keys (.env).")):
    """Move to another computer: save everything in one encrypted file (asks for a password)."""
    from jobhunter.interface.menus.transfer import export_flow
    if not ui.interactive():
        _fail("Run this in a terminal: it asks for a password.")
    if not export_flow(dest=str(to), include_keys=keys):
        raise typer.Exit(1)


@data_app.command("import")
def data_import(file: Path):
    """Load a transfer file made with `jh data export` on another computer."""
    from jobhunter.interface.menus.transfer import import_flow
    if not ui.interactive():
        _fail("Run this in a terminal: it asks for the password.")
    if not import_flow(file=str(file)):
        raise typer.Exit(1)


@data_app.command("move")
def data_move(dest: Optional[Path] = typer.Argument(None, help="Folder to keep the data in, e.g. a USB drive."),
              back: bool = typer.Option(False, "--back", help="Move the data back into the tool folder.")):
    """Portable mode: move all personal data to another folder (or back)."""
    from jobhunter.core import files
    from jobhunter.services import portable
    if not back and dest is None:
        _fail("Give a folder, or --back.")
    try:
        r = portable.move(None if back else dest)
    except portable.MoveError as e:
        _fail(str(e))
    ui.ok(f"Moved {', '.join(r.moved) or 'nothing'} ({files.human(r.size)}) to {r.dest}.")


@app.command()
def reset(logins: bool = typer.Option(False, "--logins", help="Delete saved website logins."),
          history: Optional[str] = typer.Option(None, "--history", help="Clear this profile's jobs, gigs and applications."),
          all_: bool = typer.Option(False, "--all", help="Delete ALL data, keep the tool (asks for a code)."),
          yes: bool = typer.Option(False, "--yes", help="Skip the yes/no question for --logins / --history.")):
    """Gentle clean-ups, or a full data reset."""
    from jobhunter.interface.menus import privacy as pm
    from jobhunter.services import destroy, privacy as pv
    if not (logins or history or all_):
        _fail("Choose --logins, --history NAME or --all.")
    if all_:
        if not pm.destroy_flow(mode=destroy.DATA):
            raise typer.Exit(1)
        return
    if logins:
        if yes or confirm.yes_no("Delete all saved website logins?"):
            try:
                ui.ok(f"Logged out: {', '.join(pv.log_out()) or 'nothing saved'}.")
            except pv.InUse as e:
                _fail(str(e))
    if history:
        if not storage.Profile(history).exists():
            _fail(f"No profile '{history}'.")
        if yes or confirm.yes_no(f"Clear '{history}''s jobs, gigs and applications (a backup is made)?"):
            c = pv.clear_history(history)
            ui.ok(f"Cleared {c['jobs']} jobs and {c['gigs']} gigs.")


@app.command()
def destroy(keep_tool: bool = typer.Option(False, "--keep-tool", help="Delete all data but keep the tool."),
            everything: bool = typer.Option(False, "--everything", help="Delete data and the tool."),
            dry_run: bool = typer.Option(False, "--dry-run", help="Show what would be deleted; delete nothing."),
            playwright: Optional[bool] = typer.Option(None, "--playwright/--no-playwright",
                                                      help="Also delete Playwright's browser download.")):
    """Panic delete: remove your data, or your data and the tool. Always asks for a code."""
    from jobhunter.interface.menus.privacy import destroy_flow
    from jobhunter.services import destroy as d
    if keep_tool and everything:
        _fail("Choose --keep-tool or --everything, not both.")
    mode = d.DATA if keep_tool else d.ALL if everything else None
    if mode is None and not ui.interactive():
        _fail("Choose --keep-tool or --everything (and run it in a terminal).")
    if not destroy_flow(mode=mode, dry_run=dry_run, playwright=playwright) and not dry_run:
        raise typer.Exit(1)


app.command("panic", help="Same as `jh destroy`.")(destroy)


# ------------------------------------------------------------------ other
@app.command()
def doctor(share: bool = typer.Option(False, "--share", help="Plain report with names and paths hidden, "
                                                               "safe to paste into a bug report.")):
    """Check that everything is installed and configured."""
    if share:
        from jobhunter.services import doctor as d
        print(d.report())
        return
    from jobhunter.interface.menus.system import doctor_view
    if not doctor_view():
        raise typer.Exit(1)


@app.command()
def update(check_only: bool = typer.Option(False, "--check", help="Only say whether an update exists.")):
    """Get the latest version (your profiles and data aren't touched)."""
    from jobhunter.interface.menus.transfer import update_flow
    if check_only:
        from jobhunter.services import update as u
        try:
            _, _, log = u.check()
        except (u.UpdateError, FileNotFoundError) as e:
            _fail(str(e))
        ui.info(f"{len(log)} update(s) available. Run `jh update`." if log else "You have the latest version.")
        return
    if not update_flow():
        raise typer.Exit(1)


@app.command()
def stats():
    """Counts by status."""
    from jobhunter.interface.menus.jobs import stats as show
    show(_cfg())


@app.command()
def schedule(action: str = typer.Argument("status", help="on | off | status")):
    """Automatic daily job search and weekend gig search."""
    from jobhunter.interface.menus.system import describe_schedule
    from jobhunter.services import schedule as s
    try:
        if action == "on":
            describe_schedule()
            s.install()
            ui.ok("Scheduled.")
        elif action == "off":
            ui.ok(f"Removed {s.remove()} entries.")
        else:
            cur = s.status()
            ui.info("ON:\n" + "\n".join(cur) if cur else "OFF. Turn on with `jh schedule on`.")
    except s.ScheduleError as e:
        _fail(str(e))


@app.command()
def menu():
    """Open the interactive menu."""
    from jobhunter.interface.menus import main_menu
    main_menu()


def main():
    if os.name == "nt":  # UTF-8 output on Windows consoles
        for s in (sys.stdout, sys.stderr):
            try:
                s.reconfigure(encoding="utf-8")
            except Exception:
                pass
    try:
        app()
    except KeyboardInterrupt:
        ui.console.print()
        ui.warn("Stopped.")
        sys.exit(130)
    except storage.DataNotConnected as e:
        ui.err(str(e))
        sys.exit(1)


if __name__ == "__main__":
    main()
