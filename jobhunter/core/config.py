# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Loads config.yaml (shared rules) merged with the active profile's profile.yaml (personal settings)."""
from __future__ import annotations

import copy
from datetime import date
from pathlib import Path

import yaml

from jobhunter.core import regions, storage
class ConfigError(Exception):
    """A settings problem with a plain-English fix."""


def deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def read_yaml(path: Path) -> dict:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except FileNotFoundError:
        return {}
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        where = f" (line {mark.line + 1}, column {mark.column + 1})" if mark else ""
        raise ConfigError(f"{path.name} has a formatting mistake{where}. Check indentation and quotes there.") from e
    if not isinstance(data, dict):
        raise ConfigError(f"{path.name} should contain settings like `key: value`.")
    return data


def years_since(ym: str | None) -> float:
    try:
        y, m = (int(x) for x in str(ym).split("-")[:2])
    except Exception:
        return 0.0
    t = date.today()
    return max(0.0, round(((t.year - y) * 12 + t.month - m) / 12, 1))


REQUIRED = {
    "search": ["sites", "queries", "locations"],
    "filters": ["title_must_match_any", "title_exclude", "max_required_years", "min_score"],
    "freelance": ["queries", "weekend_hours", "hourly_rate_usd", "min_score"],
}


def load(profile: storage.Profile | None = None, need_profile: bool = True) -> dict:
    if not storage.CONFIG.exists():
        raise ConfigError(f"config.yaml is missing from {storage.APP}. Restore it from git: `git checkout config.yaml`.")
    cfg = read_yaml(storage.CONFIG)
    profile = profile or storage.active()
    if profile is None:
        if need_profile:
            names = storage.list_profiles()
            raise ConfigError("No profile selected. " + (
                f"Choose one with `jh profile use NAME` ({', '.join(names)})." if names
                else "Create one with `jh resume convert YOUR_RESUME.pdf` or `jh profile new`."))
        return cfg
    own = read_yaml(profile.settings)
    own_profile = own.get("profile") or {}
    region = regions.get(own_profile.get("region"), own_profile.get("country"))
    # layers: config.yaml < the region's defaults (job boards, country, locations) < the profile's own settings
    cfg = deep_merge(deep_merge(cfg, regions.defaults(region)), own)
    cfg["_profile"] = profile
    p = cfg.setdefault("profile", {})
    p["years_experience"] = years_since(p.get("experience_start"))
    for section, keys in REQUIRED.items():
        missing = [k for k in keys if k not in cfg.get(section, {})]
        if missing:
            raise ConfigError(f"Settings missing in `{section}`: {', '.join(missing)}. "
                              f"Add them to profiles/{profile.name}/profile.yaml or config.yaml.")
    return cfg


def save_profile_values(profile: storage.Profile, updates: dict) -> None:
    """Writes nested values into profile.yaml, keeping its comments."""
    from ruamel.yaml import YAML

    y = YAML()
    y.preserve_quotes = True
    data = y.load(profile.settings.read_text(encoding="utf-8")) if profile.settings.exists() else {}
    data = data or {}

    def put(node, upd):
        for k, v in upd.items():
            if isinstance(v, dict):
                if k not in node or not isinstance(node[k], dict):
                    node[k] = {}
                put(node[k], v)
            else:
                node[k] = v
    put(data, updates)
    profile.dir.mkdir(parents=True, exist_ok=True)
    with profile.settings.open("w", encoding="utf-8") as f:
        y.dump(data, f)
