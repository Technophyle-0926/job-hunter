# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Privacy & data: what's stored, log out, clear history, portable data, reset and panic delete."""
from __future__ import annotations

import sys
from pathlib import Path

from rich.panel import Panel

from jobhunter.core import files, storage
from jobhunter.interface import confirm, ui
from jobhunter.services import destroy, portable, privacy

LIMITS = ("Deleting here removes the files from this computer. It can't remove copies made elsewhere: "
          "backups (Time Machine, File History), cloud-synced folders, company monitoring or security logs, "
          "files you saved or sent elsewhere (exports, share packs), or anything already sent to job sites, "
          "AI tools or other people. It's a normal delete, not forensic wiping.")

KIND_LABEL = {privacy.PERSONAL: "personal", privacy.LOGINS: "logins", privacy.KEYS: "API keys",
              privacy.HISTORY: "history", privacy.SYSTEM: "system", privacy.TOOL: "tool", privacy.SHARED: "shared"}


def show_inventory() -> None:
    try:
        items = privacy.inventory()
    except storage.DataNotConnected as e:
        ui.err(str(e))
        return
    ui.title("What Job Hunter stores on this computer")
    t = ui.table("What", "Type", "Where", ("Size", {"justify": "right"}))
    for i in items:
        where = i.detail or "\n".join(str(p) for p in i.paths if p.exists() or p.is_symlink())
        t.add_row(i.label, KIND_LABEL.get(i.kind, i.kind), f"[dim]{where}[/dim]", files.human(i.size) if i.paths else "")
    ui.console.print(t)
    for w in privacy.sync_warnings():
        ui.warn(w)
    ui.console.print(f"[dim]{LIMITS}[/dim]")


def log_out_flow() -> None:
    names = [n for n in storage.list_profiles() if storage.Profile(n).browser.exists()]
    if not names:
        ui.info("No saved website logins.")
        return
    ui.info(f"Saved logins exist for: {', '.join(names)}. You'll need to log in again next time you apply.")
    if not confirm.yes_no("Delete all saved website logins?"):
        return
    try:
        done = privacy.log_out(names)
        ui.ok(f"Logged out: {', '.join(done)}.")
    except privacy.InUse as e:
        ui.err(str(e))


def clear_history_flow(name: str | None = None) -> None:
    from jobhunter.interface.menus.profiles import choose
    name = name or choose("Clear the history of which profile?")
    if not name:
        return
    ui.info(f"Deletes '{name}''s jobs, gigs, applications and reports. Keeps the resume and settings. "
            "A backup is made first.")
    if not confirm.yes_no(f"Clear '{name}''s history?"):
        return
    c = privacy.clear_history(name)
    ui.ok(f"Cleared {c['jobs']} jobs and {c['gigs']} gigs.")


def portable_flow() -> None:
    try:
        root, is_portable, connected = portable.status()
    except storage.DataNotConnected as e:
        ui.err(str(e))
        return
    ui.title("Where your data lives", f"{root}" + (" (portable)" if is_portable else " (inside the tool folder)"))
    ui.info("Portable mode keeps all personal data in another folder, e.g. a USB drive. "
            "Unplug it and nothing personal is left on this computer.")
    choices = [ui.Choice("Move my data to another folder / drive", "move")]
    if is_portable:
        choices.append(ui.Choice("Move my data back into the tool folder", "back"))
    choices.append(ui.Choice("← Back", ui.BACK))
    a = ui.select("Data location", choices)
    if a == ui.BACK:
        return
    dest = None
    if a == "move":
        dest = ui.path("Folder to keep the data in (e.g. /Volumes/USB/JobHunter or E:\\JobHunter)")
        if not dest:
            return
    target = "the tool folder" if dest is None else dest
    if not ui.confirm(f"Move all profiles, logs, backups and keys to {target}?", True):
        return
    try:
        with ui.console.status("Copying and checking…"):
            r = portable.move(Path(dest) if dest else None)
        ui.ok(f"Moved {', '.join(r.moved) or 'nothing'} ({files.human(r.size)}) to {r.dest}.")
    except portable.MoveError as e:
        ui.err(str(e))


# ------------------------------------------------------------------ reset / panic delete
def destroy_flow(mode: str | None = None, dry_run: bool = False, playwright: bool | None = None) -> bool:
    ui.console.print(Panel("[bold]Reset or delete everything[/]\nUse this to remove Job Hunter and your data from "
                           "this computer (for example a work laptop).", border_style="red", expand=False))
    if mode is None:
        mode = ui.select("What should be deleted?", [
            ui.Choice("Cancel", "cancel"),
            ui.Choice(destroy.MODES[destroy.DATA], destroy.DATA),
            ui.Choice(destroy.MODES[destroy.ALL], destroy.ALL)])
        if mode in ("cancel", ui.BACK):
            ui.info("Cancelled. Nothing was deleted.")
            return False
    problems = destroy.preflight(mode)
    if problems:
        for p in problems:
            ui.err(p)
        ui.info("Nothing was deleted.")
        return False
    if mode == destroy.ALL and playwright is None:
        playwright = ui.interactive() and ui.confirm(
            "Also delete Playwright's browser download (~150-500 MB)? Other projects using Playwright would need it "
            "again.", default=False)
    steps = destroy.plan(mode, include_playwright=bool(playwright))
    t = ui.table("#", "Step", ("Size", {"justify": "right"}), title=destroy.MODES[mode])
    for n, st in enumerate(steps, 1):
        t.add_row(str(n), st.label, files.human(st.size) if st.size else "")
    ui.console.print(t)
    ui.console.print(f"[bold]Total:[/] {files.human(sum(s.size for s in steps))}")
    for w in privacy.sync_warnings():
        ui.warn(w)
    ui.console.print(Panel(LIMITS, title="What this can't do", border_style="yellow"))
    if dry_run:
        ui.info("Dry run: nothing was deleted.")
        return False
    if not confirm.type_code("delete the items above"):
        return False

    def show(st, msg, error):
        if error:
            ui.err(f"{st.label}: {error}")
        else:
            ui.ok(st.label + (f" ({msg})" if msg else ""))
    rep = destroy.execute(steps, on_step=show)
    ui.console.print()
    if rep.failed:
        ui.warn(f"{len(rep.failed)} step(s) didn't complete; everything else was deleted:")
        for label, e in rep.failed:
            ui.console.print(f"  • {label}: {e}")
    else:
        ui.ok("Done." + (" Job Hunter has been removed from this computer." if mode == destroy.ALL else
                         " Job Hunter is like a fresh install."))
    for n in rep.notes:
        ui.info(n)
    if mode == destroy.ALL:
        sys.exit(0 if not rep.failed else 1)  # the tool folder is gone: don't return to the menu
    return not rep.failed


def privacy_menu() -> None:
    while True:
        a = ui.select("Privacy & data", [
            ui.Choice("What's stored on this computer", "show"),
            ui.Choice("Log out of all websites (delete saved logins)", "logout"),
            ui.Choice("Clear a profile's job history", "clear"),
            ui.Choice("Where my data lives (portable mode)", "portable"),
            ui.Choice("Move to another computer (encrypted export / import)", "move"),
            ui.Separator(),
            ui.Choice("Reset or delete everything (panic delete)…", "destroy"),
            ui.Choice("← Back", ui.BACK)])
        if a == ui.BACK:
            return
        if a == "move":
            from jobhunter.interface.menus.transfer import export_flow, import_flow
            b = ui.select("Move to another computer", [
                ui.Choice("Export: make the encrypted file on this computer", "export"),
                ui.Choice("Import: load a file made on another computer", "import"),
                ui.Choice("← Back", ui.BACK)])
            if b != ui.BACK:
                (export_flow if b == "export" else import_flow)()
            continue
        {"show": show_inventory, "logout": log_out_flow, "clear": clear_history_flow, "portable": portable_flow,
         "destroy": destroy_flow}[a]()
