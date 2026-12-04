# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Profiles menu: switch, create (resume / blank / copy / import), rename, tag, export, delete,
and "Help someone else" (convert their resume → search → share → remove their data)."""
from __future__ import annotations

from pathlib import Path

from jobhunter.core import config, files, storage
from jobhunter.interface import confirm, ui
from jobhunter.services import profiles
from jobhunter.services.profiles import ProfileError


def profiles_table() -> None:
    rows = profiles.all_info()
    if not rows:
        ui.info("No profiles yet. Create one from a resume.")
        return
    t = ui.table("", "Profile", "Person", "Tag", ("Jobs", {"justify": "right"}), ("Applied", {"justify": "right"}),
                 ("Gigs", {"justify": "right"}), "Last used", ("Size", {"justify": "right"}))
    for p in rows:
        t.add_row("●" if p.active else "", f"[b]{p.name}[/b]", f"{p.person}\n[dim]{p.title}[/dim]" if p.title else p.person,
                  p.tag, str(p.jobs), str(p.applied), str(p.gigs),
                  p.last_used.strftime("%d %b %Y") if p.last_used else "", files.human(p.size))
    ui.console.print(t)


def choose(message: str = "Which profile?") -> str | None:
    names = storage.list_profiles()
    if not names:
        ui.warn("No profiles yet. Create one from a resume first.")
        return None
    cur = storage.active_name()
    choices = [ui.Choice(f"{'● ' if n == cur else '  '}{n:<16} {profiles.describe(n)}"
                         + (f"  [{t}]" if (t := profiles.get_tag(n)) else ""), n) for n in names]
    r = ui.select(message, choices + [ui.Choice("← Back", ui.BACK)],
                  default=next((c for c in choices if c.value == cur), None))
    return None if r == ui.BACK else r


# ------------------------------------------------------------------ actions (also used by the CLI)
def delete_flow(name: str) -> bool:
    try:
        i = profiles.info(name)
    except ProfileError as e:
        ui.err(str(e))
        return False
    p = storage.Profile(name)
    ui.title(f"Delete profile '{name}'", f"{i.person} · {i.title}".strip(" ·"))
    t = ui.table("This will be deleted", "")
    t.add_row("Resume, settings, notes", "yes")
    t.add_row("Jobs / applied / gigs", f"{i.jobs} / {i.applied} / {i.gigs}")
    t.add_row("Applications and built files", "yes" if p.out.exists() else "none")
    t.add_row("Saved website logins", "yes" if p.browser.exists() else "none")
    t.add_row("Size", files.human(i.size))
    ui.console.print(t)
    how = ui.select("Back up first?", [
        ui.Choice("Cancel", "cancel"),
        ui.Choice("Back up, then delete (recommended; logins are never backed up)", "backup"),
        ui.Choice("Delete without a backup", "nobackup")])
    if how in ("cancel", ui.BACK):
        ui.info("Cancelled.")
        return False
    if not confirm.type_word(name, f"delete '{name}'"):
        return False
    try:
        z = profiles.delete(name, make_backup=(how == "backup"))
    except Exception as e:
        ui.err(f"Couldn't delete: {e}")
        return False
    ui.ok(f"Deleted profile '{name}'.")
    if z:
        ui.info(f"Backup: {z}")
    return True


def new_blank_flow() -> None:
    ui.title("New blank profile", "Fill in the basics; add the rest with Resume → Edit later")
    person = {}
    for key, label in (("name", "Full name"), ("title", "Job title (e.g. Backend Developer)"), ("email", "Email"),
                       ("phone", "Phone"), ("location", "City, Country")):
        v = ui.text(label)
        if v is None:
            ui.info("Cancelled.")
            return
        person[key] = v.strip()
    if not person["name"]:
        ui.err("A name is needed.")
        return
    name = ui.text("Profile name", profiles.unique_name(person["name"].split()[0]))
    if not name:
        return
    try:
        prof = profiles.create_blank(name, person)
    except ProfileError as e:
        ui.err(str(e))
        return
    ui.ok(f"Created '{prof.name}'. Next: Resume → Edit my resume, then Settings.")
    if not storage.active_name() or confirm.yes_no(f"Switch to '{prof.name}' now?"):
        storage.set_active(prof.name)


def copy_flow() -> None:
    src = choose("Copy which profile?")
    if not src:
        return
    dst = ui.text("Name for the copy", f"{src}-2")
    if not dst:
        return
    extras = ui.checkbox("Also copy (Space to tick, Enter to continue)",
                         [ui.Choice("Job and gig history", "history"), ui.Choice("Saved website logins", "logins")])
    if extras is None:
        return
    try:
        prof = profiles.copy(src, dst, history="history" in extras, logins="logins" in extras)
        ui.ok(f"Created '{prof.name}'. Change its targets in Settings to search for different roles.")
    except ProfileError as e:
        ui.err(str(e))


def rename_flow() -> None:
    old = choose("Rename which profile?")
    if not old:
        return
    new = ui.text("New name", old)
    if not new or new == old:
        return
    try:
        prof = profiles.rename(old, new)
        ui.ok(f"Renamed to '{prof.name}' (a backup of the old one was kept).")
    except (ProfileError, OSError) as e:
        ui.err(str(e))


def tag_flow() -> None:
    name = choose("Tag which profile?")
    if not name:
        return
    t = ui.text("Tag (e.g. 'Flutter roles'; empty to clear)", profiles.get_tag(name))
    if t is not None:
        profiles.set_tag(name, t)
        ui.ok("Saved.")


def export_flow() -> None:
    from jobhunter.core import system
    name = choose("Export which profile?")
    if not name:
        return
    opts = ui.checkbox("Include", [ui.Choice("Job and gig history", "history", checked=True),
                                   ui.Choice("Saved website logins (only for your own computers)", "logins")])
    if opts is None:
        return
    dest = ui.path("Save the zip in which folder?", str(Path.home() / "Downloads"))
    if not dest:
        return
    z = profiles.export(name, Path(dest), history="history" in opts, logins="logins" in opts)
    ui.ok(f"Exported: {z}")
    ui.warn("This zip holds personal data. Delete it once it's copied where it needs to go.")
    system.open_path(z.parent)


def import_flow() -> None:
    p = ui.path("Profile zip, share pack (.jhshare) or v1 job-hunter folder")
    if not p:
        return
    p = Path(p)
    try:
        if p.is_dir():
            prof = profiles.import_v1(p)
        elif p.suffix == ".jhshare":
            from jobhunter.services import share
            r = share.import_pack(p)
            prof = r.profile
            ui.info(f"{r.jobs_added} jobs and {r.gigs_added} gigs added.")
        else:
            prof = profiles.import_zip(p)
        ui.ok(f"Imported as '{prof.name}'.")
    except Exception as e:
        ui.err(str(e))


def help_someone_flow() -> None:
    """Their resume → a profile → search → pick → share → optionally remove their data again."""
    from jobhunter.features import gigs
    from jobhunter.interface.menus.common import SITES
    from jobhunter.interface.menus.jobs import fetch_jobs
    from jobhunter.interface.menus.resume import convert_flow
    from jobhunter.interface.menus.share import share_flow

    ui.title("Help someone else", "1 their resume → 2 search → 3 pick & share → 4 tidy up")
    p = ui.path("1/4  Their resume file (drag it here)")
    if not p:
        return
    prof = convert_flow(p, ask_switch=False)
    if not prof:
        return
    cfg = config.load(prof)
    sites = ui.checkbox("2/4  Search which job boards?", [ui.Choice(s, s, checked=s in cfg["search"]["sites"])
                                                         for s in SITES])
    if sites:
        fetch_jobs(cfg, sites)
    if confirm.yes_no("Also look for weekend freelance gigs?"):
        new, _ = gigs.fetch(cfg)
        ui.ok(f"{new} matching gigs.")
    ui.info("3/4  Choose what to share")
    share_flow(prof.name)
    ui.info("4/4  Tidy up")
    if ui.confirm(f"Remove {prof.name}'s data from this computer now? (you'll confirm by typing the name)", True):
        delete_flow(prof.name)


# ------------------------------------------------------------------ menu
def profile_menu() -> None:
    while True:
        ui.console.print()
        profiles_table()
        a = ui.select(f"Profiles (active: {storage.active_name() or 'none'})", [
            ui.Choice("Switch profile", "use"),
            ui.Choice("Help someone else (their resume → jobs → share)", "help"),
            ui.Separator(),
            ui.Choice("New from a resume file", "new"),
            ui.Choice("New blank profile", "blank"),
            ui.Choice("Duplicate a profile (e.g. different target roles)", "copy"),
            ui.Choice("Rename", "rename"),
            ui.Choice("Tag / note", "tag"),
            ui.Choice("Export to a zip", "export"),
            ui.Choice("Import (zip, share pack or v1 folder)", "import"),
            ui.Choice("Delete a profile", "delete"),
            ui.Choice("← Back", ui.BACK)])
        if a == ui.BACK:
            return
        if a == "use":
            n = choose()
            if n:
                profiles.use(n)
                ui.ok(f"Now using '{n}'.")
        elif a == "new":
            from jobhunter.interface.menus.resume import convert_flow
            p = ui.path("Resume file")
            if p:
                convert_flow(p)
        elif a == "delete":
            n = choose("Delete which profile?")
            if n:
                delete_flow(n)
        else:
            {"help": help_someone_flow, "blank": new_blank_flow, "copy": copy_flow, "rename": rename_flow,
             "tag": tag_flow, "export": export_flow, "import": import_flow}[a]()
