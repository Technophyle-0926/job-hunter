# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Settings form: the common profile values, AI helper and job boards."""
from __future__ import annotations

from jobhunter.core import config, db, regions, system
from jobhunter.features import ai, gigs, jobs
from jobhunter.interface import ui
from jobhunter.interface.menus.common import SITES, load_cfg


# ------------------------------------------------------------------ settings
FORM = [  # (path, label, kind)
    ("profile.notice_period_days", "Notice period (days)", int),
    ("profile.current_ctc_lpa", "Current salary", float),
    ("profile.expected_ctc_lpa", "Expected salary", float),
    ("profile.willing_to_relocate", "Willing to relocate", bool),
    ("profile.experience_start", "Started working (YYYY-MM)", str),
    ("targets.primary", "Main skill(s)", list),
    ("search.queries", "Job search phrases", list),
    ("search.locations", "Locations", list),
    ("filters.min_score", "Hide jobs scoring below", int),
    ("search.hours_old", "Only jobs posted within", "age"),
    ("freelance.hours_old", "Only gigs posted within", "age"),
    ("freelance.hourly_rate_usd", "Freelance rate (USD/hour)", float),
    ("freelance.weekend_hours", "Weekend hours available", int),
]


# ------------------------------------------------------------------ posting age (hours_old)
AGE_CHOICES = [("Last 24 hours", 24), ("Last 3 days", 72), ("Last 7 days", 168), ("Last 14 days", 336),
               ("Last 30 days", 720)]
AGE_MAX_HOURS = 90 * 24
AGE_WARN_HOURS = 30 * 24
AGE_HELP = "Enter a number of days (1–90) or hours (1h–2160h)."


def age_label(hours) -> str:
    """72 -> 'Last 3 days', 12 -> 'Last 12 hours', 0/None -> 'Any time (no limit)'."""
    try:
        h = int(hours or 0)
    except (TypeError, ValueError):
        return str(hours)
    if h <= 0:
        return "Any time (no limit)"
    preset = dict((hrs, name) for name, hrs in AGE_CHOICES).get(h)
    if preset:
        return preset
    if h % 24 == 0:
        d = h // 24
        return f"Last {d} day{'s' if d != 1 else ''}"
    return f"Last {h} hour{'s' if h != 1 else ''}"


def parse_age(text: str | None) -> int | None:
    """'5' -> 120 (days), '12h' -> 12 (hours). None if empty, invalid or out of range."""
    t = (text or "").strip().lower().replace(" ", "")
    hours_unit = t.endswith("h")
    if hours_unit:
        t = t[:-1]
    elif t.endswith("d"):
        t = t[:-1]
    if not t.isdigit():
        return None
    h = int(t) if hours_unit else int(t) * 24
    return h if 1 <= h <= AGE_MAX_HOURS else None


def choose_age(label: str, current) -> int | None:
    """The picker: preset windows or Custom…; returns hours, or None if cancelled."""
    choices = [ui.Choice(f"{name}{'  (current)' if h == current else ''}", h) for name, h in AGE_CHOICES]
    choices += [ui.Choice("Custom…" + (f"  (current: {age_label(current)})"
                                       if current not in [h for _, h in AGE_CHOICES] else ""), "custom"),
                ui.Choice("← Back", ui.BACK)]
    v = ui.select(label, choices)
    if v == ui.BACK or v is None:
        return None
    while v == "custom":
        raw = ui.text("Posted within how long? Days (e.g. 5), or hours with h (e.g. 12h)")
        if raw is None or not raw.strip():
            return None
        v = parse_age(raw)
        if v is None:
            ui.err(AGE_HELP)
            v = "custom"
    if v > AGE_WARN_HOURS:
        ui.warn("Some job boards only go back about 30 days; older posts may not appear.")
    return v


def _get(cfg, dotted):
    cur = cfg
    for k in dotted.split("."):
        cur = (cur or {}).get(k)
    return cur


def _nest(dotted, value):
    out = {}
    cur = out
    keys = dotted.split(".")
    for k in keys[:-1]:
        cur = cur.setdefault(k, {})
    cur[keys[-1]] = value
    return out


def choose_region(current: str = regions.DEFAULT) -> regions.Region | None:
    """Pick a country; None if cancelled."""
    choices = [ui.Choice(r.name, r.code) for r in regions.REGIONS.values()] + [ui.Choice("Another country…", "XX")]
    code = ui.select("Country you're searching in", choices,
                     default=next((c for c in choices if c.value == current), None))
    if code == ui.BACK:
        return None
    if code == "XX":
        name = ui.text("Country name")
        if not name:
            return None
        r = regions.other(name)
        if not r.indeed_country:
            ui.warn(f"The job-board scraper doesn't know '{name}': only LinkedIn will be searched.")
        return r
    return regions.get(code)


def region_flow(prof, current: regions.Region) -> None:
    r = choose_region(current.code)
    if not r:
        return
    values = {"profile": {"region": r.code, "country": r.name if r.code == "XX" else None}}
    if ui.confirm(f"Also use {r.name}'s job boards ({', '.join(r.sites)}) and locations?", True):
        d = regions.defaults(r)["search"]
        values["search"] = {"sites": d["sites"], "locations": d["locations"], "remote_locations": d["remote_locations"],
                            "country_indeed": d.get("country_indeed")}
    config.save_profile_values(prof, values)
    ui.ok(f"Country set to {r.name}. Salary is now entered in {r.salary_hint}; check your salary values.")


def settings_menu():
    while True:
        cfg = load_cfg()
        if not cfg:
            return
        prof = cfg["_profile"]
        ai_now = ai.choose(cfg)
        reg = regions.of(cfg)
        choices = [ui.Choice(f"{'Country':<28} {reg.name}", "region")]
        for key, label, kind in FORM:
            if key.endswith("_ctc_lpa"):
                label = f"{label} ({reg.salary_unit})"
            v = _get(cfg, key)
            if kind == "age":
                choices.append(ui.Choice(f"{label:<28} {age_label(v)}", key))
                continue
            shown = ", ".join(map(str, v)) if isinstance(v, list) else ("—" if v in (None, "") else str(v))
            choices.append(ui.Choice(f"{label:<28} {db.cut(shown, 60)}", key))
        choices += [ui.Separator(),
                    ui.Choice(f"{'AI helper':<28} {cfg.get('ai', {}).get('provider', 'auto')} → "
                              f"{ai.NAMES.get(ai_now, 'none found (works without AI)')}", "ai"),
                    ui.Choice(f"Job boards                   {', '.join(cfg['search']['sites'])}", "sites"),
                    ui.Choice("Open profile.yaml in a text editor (everything else)", "yaml"),
                    ui.Choice("Privacy & data (logins, history, portable data, reset)…", "privacy"),
                    ui.Choice("← Back", ui.BACK)]
        k = ui.select(f"Settings · profile '{prof.name}'", choices)
        if k == ui.BACK:
            return
        if k == "region":
            region_flow(prof, reg)
            continue
        if k == "privacy":
            from jobhunter.interface.menus.privacy import privacy_menu
            privacy_menu()
            continue
        if k == "yaml":
            system.open_path(prof.settings)
            ui.pause("Edit and save profile.yaml, then press any key…")
            try:
                config.load(prof)
                ui.ok("Settings look valid.")
            except config.ConfigError as e:
                ui.err(str(e))
            continue
        if k == "ai":
            found = ai.detect_all()
            v = ui.select("AI helper (used for tailoring, proposals, resume tidy-up)",
                          [ui.Choice("auto (first one found)", "auto")]
                          + [ui.Choice(f"{ai.NAMES[p]}{'' if p in found else '  (not found)'}", p) for p in ai.ORDER]
                          + [ui.Choice("none (never use AI)", "none")])
            if v != ui.BACK:
                config.save_profile_values(prof, {"ai": {"provider": v}})
            continue
        if k == "sites":
            v = ui.checkbox("Job boards", [ui.Choice(s, s, checked=s in cfg["search"]["sites"]) for s in SITES])
            if v:
                config.save_profile_values(prof, {"search": {"sites": v}})
            continue
        kind = dict((x[0], x[2]) for x in FORM)[k]
        label = dict((x[0], x[1]) for x in FORM)[k]
        if k.endswith("_ctc_lpa"):
            label = f"{label} in {reg.salary_hint}"
        cur = _get(cfg, k)
        if kind == "age":
            v = choose_age(label, cur)
            if v is None:
                continue
            config.save_profile_values(prof, _nest(k, v))
            ui.ok(f"Saved: {label.lower()} {age_label(v).lower()}. Applies from the next fetch; "
                  f"{'gigs' if k.startswith('freelance') else 'jobs'} already in your list stay.")
            continue
        if kind is bool:
            v = ui.confirm(label, bool(cur))
        else:
            raw = ui.text(f"{label}" + (" (comma separated)" if kind is list else ""),
                          ", ".join(map(str, cur)) if isinstance(cur, list) else ("" if cur is None else str(cur)))
            if raw is None:
                continue
            try:
                v = ([x.strip() for x in raw.split(",") if x.strip()] if kind is list
                     else (kind(raw) if raw.strip() else None))
            except ValueError:
                ui.err(f"'{raw}' isn't a valid {kind.__name__}.")
                continue
        config.save_profile_values(prof, _nest(k, v))
        ui.ok(f"Saved {label}.")
        if k.startswith(("targets", "filters", "freelance")) and ui.confirm("Re-score saved jobs and gigs now?", True):
            cfg = load_cfg()
            ui.ok(f"Re-scored {jobs.rescore(cfg)} jobs and {gigs.rescore(cfg)} gigs.")
