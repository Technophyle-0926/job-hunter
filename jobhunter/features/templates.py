# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Text templates filled from the active profile and resume (cover notes, proposals, pitches)."""
from __future__ import annotations


class _Blank(dict):
    def __missing__(self, key):
        return ""


def pitch(cfg: dict, resume: dict) -> str:
    """One sentence about you, used in cover notes, proposals and Fiverr drafts.
    Set `pitch:` in profile.yaml to write your own (placeholders like {years} work)."""
    if cfg.get("pitch"):
        return fill(cfg["pitch"], cfg, resume, _no_pitch=True)
    years = cfg["profile"].get("years_experience")
    title = (resume.get("title") or "professional").strip()
    company = cfg["profile"].get("current_company") or ""
    s = f"a {title.lower() if title.isupper() else title} with {years}+ years of experience"
    return s + (f" at {company}." if company else ".")


def fill(template: str, cfg: dict, resume: dict, _no_pitch: bool = False, **extra) -> str:
    """Fills {placeholders}: {name} {first_name} {title} {company} {years} {pitch} {portfolio} {portfolio_line}
    {primary} {top1} {top2} plus any extra values passed in."""
    c = resume.get("contact") or {}
    projects = [p.get("name") for j in resume.get("experience", []) for p in j.get("projects", []) if p.get("name")]
    projects += [p.get("name") for p in (resume.get("projects") or resume.get("open_source") or []) if p.get("name")]
    portfolio = c.get("portfolio") or c.get("github") or c.get("linkedin") or ""
    primary = (cfg.get("targets", {}).get("primary") or [""])[0]
    values = _Blank(
        name=resume.get("name", ""), first_name=(resume.get("name", "").split() or [""])[0],
        years=cfg["profile"].get("years_experience", ""), portfolio=portfolio,
        portfolio_line=f", and my work is at {portfolio}" if portfolio else "",
        primary=primary.title() if primary.islower() else primary,
        top1=projects[0] if projects else "", top2=projects[1] if len(projects) > 1 else (projects[0] if projects else ""),
        resume_title=resume.get("title", ""))
    if not _no_pitch:
        values["pitch"] = pitch(cfg, resume)
    values.update({k: v for k, v in extra.items() if v is not None})
    return template.format_map(values)
