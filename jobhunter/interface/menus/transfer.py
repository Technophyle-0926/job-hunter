# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Move to another computer (encrypted export / import) and `jh update`."""
from __future__ import annotations

from pathlib import Path

from jobhunter.core import files, storage, system
from jobhunter.interface import ui
from jobhunter.services import transfer, update


def counts_table(title: str, rows: dict[str, dict]) -> None:
    t = ui.table("Profile", ("Jobs", {"justify": "right"}), ("Applied", {"justify": "right"}),
                 ("Gigs", {"justify": "right"}), title=title)
    for name, c in rows.items():
        t.add_row(name, str(c["jobs"]), str(c["applied"]), str(c["gigs"]))
    ui.console.print(t)


def ask_new_password() -> str | None:
    while True:
        a = ui.password(f"Choose a password for the file (at least {transfer.MIN_PASSWORD} characters)")
        if a is None:
            return None
        if len(a) < transfer.MIN_PASSWORD:
            ui.err("Too short.")
            continue
        if ui.password("Type it again") != a:
            ui.err("The passwords didn't match.")
            continue
        return a


def export_flow(dest: str | None = None, include_keys: bool | None = None, password: str | None = None) -> bool:
    ui.title("Move to another computer · export",
             "One encrypted file with every profile, its jobs history, applications and notes")
    names = storage.list_profiles()
    if not names:
        ui.warn("There are no profiles to export.")
        return False
    if include_keys is None:
        include_keys = storage.env_file().exists() and ui.confirm(
            "Include API keys (.env)? Only if the other computer is yours.", default=False)
    dest = dest or ui.path("Save the file in which folder?", str(Path.home() / "Desktop"))
    if not dest:
        return False
    password = password or ask_new_password()
    if not password:
        ui.info("Cancelled.")
        return False
    try:
        with ui.console.status("Packing and encrypting…"):
            out, s = transfer.export(Path(dest), password, include_keys=include_keys)
    except transfer.TransferError as e:
        ui.err(str(e))
        return False
    ui.ok(f"Saved {out} ({files.human(out.stat().st_size)}, {s.files} files).")
    counts_table("What's inside (compare after importing)", s.profiles)
    if s.notes:
        ui.info(f"Also inside: {', '.join(s.notes)}" + (" and API keys." if s.keys else "."))
    ui.info("Not inside: saved website logins (log in again on the new computer), logs, backups, share packs.")
    ui.warn("Keep the password safe: without it the file can't be opened. Move the file by USB, AirDrop or "
            "your own cloud storage, not a work account.")
    system.open_path(out.parent)
    return True


def import_flow(file: str | None = None, password: str | None = None, conflict: str | None = None) -> bool:
    ui.title("Move to another computer · import")
    file = file or ui.path("The .jhbackup file")
    if not file:
        return False
    password = password if password is not None else ui.password("Password")
    if password is None:
        return False
    try:
        with ui.console.status("Decrypting and checking every file…"):
            opened = transfer.open_file(Path(file), password)
    except transfer.TransferError as e:
        ui.err(str(e))
        return False
    try:
        m = opened.manifest
        ui.ok(f"File checked: made {m.get('created', '?')} with Job Hunter {m.get('app_version', '?')}.")
        counts_table("In the file", opened.profiles)
        choices = {}
        for name in opened.conflicts():
            if conflict:
                choices[name] = conflict
                continue
            a = ui.select(f"A profile called '{name}' already exists here", [
                ui.Choice("Replace it with the one in the file (the current one is backed up first)", transfer.REPLACE),
                ui.Choice("Keep both (import as a new name)", transfer.KEEP_BOTH),
                ui.Choice("Skip it", transfer.SKIP)])
            if a == ui.BACK:
                ui.info("Cancelled. Nothing was changed.")
                return False
            choices[name] = a
        if not conflict and not ui.confirm("Import now?", True):
            ui.info("Cancelled. Nothing was changed.")
            return False
        r = transfer.apply(opened, choices)
    finally:
        opened.close()
    for src, dst in r.imported.items():
        ui.ok(f"Imported '{src}'" + (f" as '{dst}'" if dst != src else ""))
    for n in r.skipped:
        ui.info(f"Skipped '{n}'.")
    for b in r.backups:
        ui.info(f"Backup of the replaced profile: {b}")
    if r.notes:
        ui.ok(f"Restored notes: {', '.join(r.notes)}")
    if r.keys:
        ui.ok("Restored API keys (.env).")
    if r.mismatched:
        ui.err(f"Counts differ for: {', '.join(r.mismatched)}. Keep the transfer file and report this.")
        return False
    counts_table("Now on this computer", {d: transfer._counts(d) for d in r.imported.values()})
    ui.info("Next: run `jh doctor`, then log in to job sites again when you first apply.")
    return True


def update_flow() -> bool:
    try:
        with ui.console.status("Checking for updates…"):
            before, after, log = update.check()
        if not log:
            ui.ok("You have the latest version.")
            return True
        ui.info(f"{len(log)} update(s) available:")
        for line in log[:15]:
            ui.console.print(f"  • {line}")
        if ui.interactive() and not ui.confirm("Update now? Your profiles and data aren't touched.", True):
            return False
        with ui.console.status("Updating…"):
            r = update.update()
        ui.ok(f"Updated {r.before} → {r.after}. Restart `jh` to use the new version.")
        return True
    except update.UpdateError as e:
        ui.err(str(e))
        return False
    except FileNotFoundError:
        ui.err("git isn't installed. Install it, or re-run the installer.")
        return False
