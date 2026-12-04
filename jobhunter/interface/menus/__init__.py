# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Arrow-key menus: ↑↓ move, Space ticks, Enter chooses, Esc goes back.

One module per area; every action is also a plain `jh` command (interface/cli.py).
"""
from __future__ import annotations

from jobhunter import CREDIT, __version__
from jobhunter.core import storage
from jobhunter.interface import ui
from jobhunter.interface.menus.common import load_cfg
from jobhunter.interface.menus.gigs import gigs_menu
from jobhunter.interface.menus.jobs import jobs_menu, stats
from jobhunter.interface.menus.privacy import privacy_menu
from jobhunter.interface.menus.profiles import profile_menu
from jobhunter.interface.menus.resume import resume_menu
from jobhunter.interface.menus.settings import settings_menu
from jobhunter.interface.menus.share import share_flow
from jobhunter.interface.menus.system import doctor_view, schedule_menu
from jobhunter.services import profiles

NEEDS_PROFILE = "convert a resume first"


def main_menu() -> None:
    ui.title(f"Job Hunter {__version__}", f"{CREDIT} · ↑↓ move · Space tick · Enter choose · Esc back")
    while True:
        try:
            name = storage.active_name()
        except storage.DataNotConnected as e:
            ui.err(str(e))
            a = ui.select("Data drive not connected", [ui.Choice("Try again", "retry"),
                                                       ui.Choice("Privacy & data", "privacy"), ui.Choice("Quit", "quit")])
            if a == "privacy":
                privacy_menu()
            elif a != "retry":
                return
            continue
        if not name:
            ui.info("Welcome! Start by converting a resume: it creates a profile.")
        who = profiles.describe(name) if name else "no profile yet"
        off = None if name else NEEDS_PROFILE
        a = ui.select(f"Main menu · {who}", [
            ui.Choice("Jobs: find, review and apply", "jobs", disabled=off),
            ui.Choice("Weekend freelance gigs", "gigs", disabled=off),
            ui.Choice("Resume: convert, rebuild, edit", "resume"),
            ui.Choice("Share matches with someone", "share", disabled=off),
            ui.Choice("Profiles", "profiles"),
            ui.Choice("Settings", "settings", disabled=off),
            ui.Choice("Privacy & data", "privacy"),
            ui.Choice("Stats", "stats", disabled=off),
            ui.Choice("Doctor (check my setup)", "doctor"),
            ui.Choice("Schedule automatic searches", "schedule"),
            ui.Choice("Update Job Hunter", "update"),
            ui.Choice("Quit", "quit")], hint="↑↓ move · Enter select · Esc quit")
        if a in ("quit", ui.BACK):
            return
        try:
            if a in ("jobs", "gigs", "stats"):
                cfg = load_cfg()
                if cfg:
                    {"jobs": jobs_menu, "gigs": gigs_menu, "stats": stats}[a](cfg)
            elif a == "update":
                from jobhunter.interface.menus.transfer import update_flow
                update_flow()
            elif a == "doctor":
                doctor_view()
                ui.pause()
            else:
                {"resume": resume_menu, "share": share_flow, "profiles": profile_menu, "settings": settings_menu,
                 "privacy": privacy_menu, "schedule": schedule_menu}[a]()
        except KeyboardInterrupt:
            ui.warn("Stopped.")
