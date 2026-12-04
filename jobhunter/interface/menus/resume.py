# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Resume menu: convert any resume, rebuild, edit, ATS check."""
from __future__ import annotations

import json
from pathlib import Path

from jobhunter.core import config, storage, system
from jobhunter.features import ai
from jobhunter.features.resume import ats, convert, extract, render, schema
from jobhunter.interface import ui
from jobhunter.interface.menus.review import review, show_summary
from jobhunter.services import profiles


# ------------------------------------------------------------------ fitting to the page
def trim_to_fit(r: dict, pdf: Path, max_pages: int, yes: bool) -> tuple[dict, int]:
    _, pages, level = render.build(r, pdf, max_pages=max_pages)
    while pages > max_pages:
        ui.warn(f"The resume is {pages} pages even at the tightest spacing; it needs to be {max_pages}.")
        bullets = list(schema.all_bullets(r))
        if yes or not ui.interactive() or not bullets:
            if not bullets:
                break
            # drop the last bullet of the longest list (non-interactive)
            label, lst, _ = max(bullets, key=lambda b: (len(b[1]), b[2]))
            ui.info(f"Removed a bullet from {label}: {lst[-1][:70]}…")
            lst.pop()
        else:
            choices = [ui.Choice(f"{label[:28]:<28} {lst[i][:80]}", (id(lst), i), checked=True) for label, lst, i in bullets]
            keep = ui.checkbox("Untick bullets to remove (Space), then Enter", choices)
            if keep is None:
                break
            keep = set(keep)
            lists = {id(lst): lst for _, lst, _ in bullets}
            for lid, lst in lists.items():
                lst[:] = [b for i, b in enumerate(lst) if (lid, i) in keep]
        _, pages, level = render.build(r, pdf, max_pages=max_pages)
    return r, pages


def convert_flow(src: str | Path, name: str | None = None, use_ai: bool | None = None, yes: bool = False,
                 pages: int = 1, open_after: bool = True, ask_switch: bool = True) -> storage.Profile | None:
    """Convert → review → save as a profile → build PDF/HTML → ATS check.
    use_ai: None = use one if found, True = require one, False = never.
    ask_switch: offer to make the new profile the active one."""
    src = Path(ui.clean_path(str(src)))
    if not src.exists():
        ui.err(f"File not found: {src}")
        return None
    ui.title("Convert resume", f"{src.name} → resume.json + PDF + HTML")
    try:
        with ui.console.status("Reading the file…"):
            resume, source, notes = convert.load_any(src)
    except extract.ExtractError as e:
        ui.err(str(e))
        return None
    except Exception as e:
        ui.err(f"Couldn't read {src.name}: {type(e).__name__}: {e}")
        return None
    ui.ok("Read the file and parsed it with the built-in parser (no AI needed).")
    for n in notes:
        ui.warn(n)

    cfg = config.load(need_profile=False)
    flags = []
    if use_ai is not False and src.suffix.lower() != ".json":
        provider = ai.choose(cfg)
        if provider:
            improved = convert.ai_improve(resume, source, cfg, storage.logs_dir() / "convert")
            if not improved:
                ui.warn("The AI didn't give a usable answer; keeping the built-in parser's result.")
            else:
                flags = convert.unsupported(improved, source)
                resume = schema.normalize(improved)
                ui.ok(f"Tidied with {ai.NAMES[provider]}." + (f" {len(flags)} line(s) need a check." if flags else
                                                               " Everything matches your file."))
        elif use_ai:
            ui.warn("No AI tool found (Antigravity, Claude Code, Gemini, Ollama). Using the built-in parser only.")

    if yes or not ui.interactive():
        if flags:
            ui.warn(f"Dropping {len(flags)} AI line(s) that mention things not in your file (run without --yes to review).")
            resume = schema.normalize(convert.drop_unsupported(resume, flags))
        show_summary(resume)
        errors, warns = schema.problems(resume)
        for w in warns:
            ui.warn(w)
        if errors:
            for e in errors:
                ui.err(e)
            return None
    else:
        resume = review(resume, flags)
        if resume is None:
            ui.info("Cancelled. Nothing was saved.")
            return None

    # where to save
    existing = storage.list_profiles()
    default_name = profiles.unique_name((resume["name"].split() or ["me"])[0])
    if name:
        prof_name = storage.slugify(name, 30)
    elif yes or not ui.interactive():
        prof_name = default_name
    else:
        choices = [ui.Choice(f"New profile '{default_name}'", default_name)]
        choices += [ui.Choice(f"Replace the resume in '{n}' ({profiles.describe(n)})", n) for n in existing]
        choices.append(ui.Choice("New profile with another name…", "__other__"))
        prof_name = ui.select("Save it where?", choices)
        if prof_name == ui.BACK:
            return None
        if prof_name == "__other__":
            prof_name = storage.slugify(ui.text("Profile name", default_name) or default_name, 30)

    prof = storage.Profile(prof_name)
    new_profile = not prof.settings.exists()
    settings = None
    if new_profile:
        cands = profiles.primary_candidates(resume)
        primary = cands[0] if cands else ""
        if cands and not yes and ui.interactive():
            pick = ui.select("Your main skill (used to score jobs and gigs)",
                             [ui.Choice(c, c) for c in cands] + [ui.Choice("Something else…", "__other__")])
            if pick == "__other__":
                primary = (ui.text("Main skill", primary) or primary).strip().lower()
            elif pick != ui.BACK:
                primary = pick
        region = None
        if not yes and ui.interactive():
            from jobhunter.core import regions
            from jobhunter.interface.menus.settings import choose_region
            c = resume.get("contact", {}) or {}
            guessed = regions.guess(c.get("location", ""), c.get("phone", ""))
            ui.info(f"Country for the job search: {regions.get(guessed).name} (guessed from the resume).")
            if not ui.confirm("Is that right?", True):
                r = choose_region(guessed)
                region = r
        settings = profiles.profile_yaml(resume, primary, region=region)
    elif prof.resume.exists():
        backup = prof.resume.with_suffix(".json.bak")
        backup.write_text(prof.resume.read_text(encoding="utf-8"), encoding="utf-8")
        ui.info(f"Old resume.json kept as {backup.name}.")
    profiles.save(prof_name, resume, settings)
    if not storage.active_name() or (new_profile and ask_switch and not yes and ui.interactive()
                                   and ui.confirm(f"Switch to '{prof_name}' now?", True)):
        storage.set_active(prof_name)

    # build
    pdf = prof.out / f"{render.file_stem(resume)}_Resume.pdf"
    prof.out.mkdir(parents=True, exist_ok=True)
    with ui.console.status("Building PDF and HTML…"):
        resume, n_pages = trim_to_fit(resume, pdf, pages, yes)
    profiles.save(prof_name, resume)   # save any trims
    ui.ok(f"Saved profiles/{prof_name}/resume.json")
    ui.ok(f"Built {pdf.relative_to(storage.data_root())} ({n_pages} page{'s' if n_pages != 1 else ''}) and the .html next to it")

    results = ats.check(pdf, resume, max_pages=pages)
    bad = [m for okk, m in results if not okk]
    ui.title("ATS check", "Can resume-reading software read it back?")
    for okk, m in results:
        (ui.ok if okk else ui.warn)(m)
    if not bad:
        ui.ok("All checks passed.")
    if new_profile:
        ui.info(f"Settings for job search were written to profiles/{prof_name}/profile.yaml. Check them (Settings menu).")
    if open_after and not yes and ui.interactive() and ui.confirm("Open the PDF now?", True):
        system.open_path(pdf)
    return prof


# ------------------------------------------------------------------ resume
def build_my_resume(cfg=None, pages: int = 1, open_after: bool = True):
    from jobhunter.features.resume import ats, render, schema

    prof = storage.active()
    if not prof or not prof.resume.exists():
        ui.err("No resume in this profile yet. Convert one first.")
        return None
    r = schema.normalize(json.loads(prof.resume.read_text(encoding="utf-8")))
    errors, warns = schema.problems(r)
    for e in errors:
        ui.err(e)
    if errors:
        return None
    for w in warns:
        ui.warn(w)
    pdf = prof.out / f"{render.file_stem(r)}_Resume.pdf"
    prof.out.mkdir(parents=True, exist_ok=True)
    with ui.console.status("Building PDF and HTML…"):
        _, n, level = render.build(r, pdf, max_pages=pages)
    (ui.ok if n <= pages else ui.warn)(f"{pdf} ({n} page{'s' if n != 1 else ''})")
    bad = [m for okk, m in ats.check(pdf, r, pages) if not okk]
    for m in bad:
        ui.warn(m)
    if not bad:
        ui.ok("ATS check passed.")
    if open_after and ui.interactive() and ui.confirm("Open it?", True):
        system.open_path(pdf)
    return pdf


def edit_my_resume():
    prof = storage.active()
    if not prof or not prof.resume.exists():
        ui.err("No resume in this profile yet.")
        return
    r = review(json.loads(prof.resume.read_text(encoding="utf-8")))
    if r is None:
        return
    prof.resume.with_suffix(".json.bak").write_text(prof.resume.read_text(encoding="utf-8"), encoding="utf-8")
    profiles.save(prof.name, schema.normalize(r))
    ui.ok("Saved. Rebuilding…")
    build_my_resume()


def ats_any():
    from jobhunter.features.resume import ats, schema

    p = ui.path("PDF to check (drag it here)")
    if not p:
        return
    prof = storage.active()
    r = schema.normalize(json.loads(prof.resume.read_text(encoding="utf-8"))) if prof and prof.resume.exists() else schema.normalize({})
    for okk, m in ats.check(Path(p), r, 2):
        (ui.ok if okk else ui.warn)(m)


def resume_menu():
    while True:
        a = ui.select("Resume", [
            ui.Choice("Convert a resume (PDF, Word, text) into this format", "convert"),
            ui.Choice("Rebuild my PDF + HTML", "build"),
            ui.Choice("Edit my resume", "edit"),
            ui.Choice("Check any PDF with the ATS check", "ats"),
            ui.Choice("Open my output folder", "folder"),
            ui.Choice("← Back", ui.BACK)])
        if a == ui.BACK:
            return
        if a == "convert":
            p = ui.path("Resume file (drag it into this window, or type the path)")
            if p:
                provider = ai.choose(config.load(need_profile=False))
                use = False
                if provider:
                    use = ui.select("Tidy it up with AI too?", [
                        ui.Choice(f"Yes, use {ai.NAMES[provider]} (checked against your file)", True),
                        ui.Choice("No, built-in parser only", False)])
                    use = False if use == ui.BACK else use
                convert_flow(p, use_ai=use)
        elif a == "build":
            build_my_resume()
        elif a == "edit":
            edit_my_resume()
        elif a == "ats":
            ats_any()
        elif a == "folder":
            prof = storage.active()
            if prof:
                prof.out.mkdir(parents=True, exist_ok=True)
                system.open_path(prof.out)
