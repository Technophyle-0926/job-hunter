# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Doctor results and the schedule menu."""
from __future__ import annotations

from jobhunter.interface import ui
from jobhunter.services import doctor, schedule

MARK = {doctor.OK: "[green]OK[/]", doctor.OPTIONAL: "[yellow]optional[/]", doctor.WARN: "[yellow]WARN[/]",
        doctor.FIX: "[red]FIX[/]"}


def doctor_view() -> bool:
    ui.title("Doctor", doctor.header())
    with ui.console.status("Checking…"):
        checks = doctor.run_checks()
    t = ui.table("Check", "Result")
    for c in checks:
        t.add_row(c.name, f"{MARK[c.status]}  {c.message}")
    ui.console.print(t)
    good = not any(c.status == doctor.FIX for c in checks)
    (ui.ok if good else ui.warn)("All good." if good else "Fix the items marked FIX.")
    return good


def describe_schedule() -> None:
    t = ui.table("When", "What")
    for _, when, _, _, args in schedule.TASKS:
        t.add_row(when, "Find new jobs" if args[0] == "jobs" else "Find weekend freelance gigs")
    ui.console.print(t)
    ui.info("Runs for the active profile; output goes to logs/scheduled.log. The computer must be awake. "
            "Nothing is ever applied to automatically.")


def schedule_menu() -> None:
    cur = schedule.status()
    ui.title("Automatic searches", f"currently {'ON' if cur else 'OFF'}")
    describe_schedule()
    a = ui.select("Schedule", [ui.Choice("Re-install" if cur else "Turn on", "on"),
                               ui.Choice("Turn off", "off", disabled=None if cur else "not on"),
                               ui.Choice("← Back", ui.BACK)])
    try:
        if a == "on" and ui.confirm("Add these to your system scheduler?", True):
            schedule.install()
            ui.ok("Scheduled.")
        elif a == "off":
            ui.ok(f"Removed {schedule.remove()} entries.")
    except schedule.ScheduleError as e:
        ui.err(str(e))
