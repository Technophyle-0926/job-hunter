# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Small helpers shared by the menus."""
from __future__ import annotations

from jobhunter.core import config
from jobhunter.interface import ui


SITES = ["linkedin", "indeed", "naukri", "glassdoor", "zip_recruiter", "seek", "bayt", "google"]


def load_cfg() -> dict | None:
    try:
        return config.load()
    except config.ConfigError as e:
        ui.err(str(e))
        return None
