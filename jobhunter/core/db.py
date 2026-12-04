# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""SQLite storage for jobs and gigs (one database per profile)."""
from __future__ import annotations

import hashlib
import math
import re
import sqlite3
from datetime import datetime

from jobhunter.core import storage
JOB_STATUSES = ("new", "later", "applied", "interview", "offer", "rejected", "skipped", "filtered")
GIG_STATUSES = ("new", "later", "proposed", "won", "lost", "skipped", "filtered")
JOB_FIELDS = ("site", "title", "company", "location", "url", "url_direct", "description", "date_posted",
              "experience", "is_remote", "salary", "company_rating")

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
  key TEXT PRIMARY KEY,
  site TEXT, title TEXT, company TEXT, location TEXT,
  url TEXT, url_direct TEXT, description TEXT, date_posted TEXT,
  experience TEXT, is_remote INTEGER, salary TEXT, company_rating REAL,
  tier TEXT, score INTEGER, reasons TEXT,
  status TEXT DEFAULT 'new', first_seen TEXT, updated_at TEXT, notes TEXT
);
CREATE TABLE IF NOT EXISTS gigs (
  key TEXT PRIMARY KEY, platform TEXT, title TEXT, url TEXT, description TEXT,
  kind TEXT, budget TEXT, usd_min REAL, usd_max REAL, skills TEXT, bids INTEGER, avg_bid TEXT,
  posted TEXT, score INTEGER, reasons TEXT,
  status TEXT DEFAULT 'new', first_seen TEXT, updated_at TEXT, notes TEXT
);
"""


def connect(profile: storage.Profile) -> sqlite3.Connection:
    profile.dir.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(profile.db)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def norm(s: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def job_key(company: str, title: str) -> str:
    # Same company + same title on LinkedIn and Naukri = one job.
    return hashlib.sha1(f"{norm(company)}|{norm(title)}".encode()).hexdigest()[:16]


def clean(v):
    if v is None:
        return None
    if isinstance(v, float) and math.isnan(v):
        return None
    s = str(v).strip()
    return None if not s or s.lower() in ("nan", "none", "nat") else s


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def cut(s, n: int) -> str:
    s = (s or "").replace("\n", " ")
    return s if len(s) <= n else s[: n - 1] + "…"
