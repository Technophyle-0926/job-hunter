# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Section-by-section resume editor used after converting and by `jh resume edit`."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path

from jobhunter.core import storage, system
from jobhunter.features.resume import render, schema
from jobhunter.features.resume.convert import drop_unsupported
from jobhunter.interface import ui


# ------------------------------------------------------------------ interactive review
def _edit_text(label: str, value: str, multiline: bool = False) -> str:
    r = ui.text(label, value or "", multiline=multiline)
    return value if r is None else r.strip()


def _edit_fields(obj: dict, fields: list[tuple[str, str]]) -> None:
    while True:
        choices = [ui.Choice(f"{label:<12} {obj.get(key) or '—'}"[:110], key) for key, label in fields]
        choices.append(ui.Choice("← Done", ui.BACK))
        k = ui.select("Pick a field to edit", choices)
        if k == ui.BACK:
            return
        label = dict(fields)[k]
        obj[k] = _edit_text(label, obj.get(k, ""))


def _edit_bullets(bullets: list[str], label: str) -> None:
    while True:
        a = ui.select(f"{label}: {len(bullets)} bullet(s)", [
            ui.Choice("Keep / remove bullets (Space to tick)", "keep"),
            ui.Choice("Edit one bullet", "edit"),
            ui.Choice("Add a bullet", "add"),
            ui.Choice("← Done", ui.BACK)])
        if a == ui.BACK:
            return
        if a == "keep" and bullets:
            keep = ui.checkbox("Ticked bullets are kept",
                               [ui.Choice(b[:110], i, checked=True) for i, b in enumerate(bullets)])
            if keep is not None:
                bullets[:] = [b for i, b in enumerate(bullets) if i in keep]
        elif a == "edit" and bullets:
            i = ui.select("Which bullet?", [ui.Choice(b[:110], i) for i, b in enumerate(bullets)])
            if i != ui.BACK:
                bullets[i] = _edit_text("Bullet", bullets[i])
        elif a == "add":
            t = ui.text("New bullet")
            if t and t.strip():
                bullets.append(t.strip())


def _edit_list(items: list[dict], what: str, fields, label_of, new_item, extra=None) -> None:
    while True:
        choices = [ui.Choice(label_of(x)[:110], i) for i, x in enumerate(items)]
        choices += [ui.Separator(), ui.Choice(f"+ Add {what}", "add"), ui.Choice("← Done", ui.BACK)]
        i = ui.select(f"{what.title()} ({len(items)})", choices)
        if i == ui.BACK:
            return
        if i == "add":
            items.append(new_item())
            i = len(items) - 1
        x = items[i]
        acts = [ui.Choice("Edit details", "fields")]
        if extra:
            acts += extra(x)
        acts += [ui.Choice("Move up", "up"), ui.Choice(f"Delete this {what}", "del"), ui.Choice("← Back", ui.BACK)]
        while True:
            a = ui.select(label_of(x)[:80] or f"(new {what})", acts)
            if a == ui.BACK:
                break
            if a == "fields":
                _edit_fields(x, fields)
            elif a == "up" and i > 0:
                items[i - 1], items[i] = items[i], items[i - 1]
                break
            elif a == "del":
                if ui.confirm(f"Delete '{label_of(x)[:60]}'?"):
                    items.pop(i)
                    break
            elif isinstance(a, str) and a.startswith("bullets"):
                _edit_bullets(x.setdefault("bullets", []), label_of(x)[:40])
            elif a == "projects":
                _edit_list(x.setdefault("projects", []), "project", [("name", "Name"), ("tagline", "Tagline")],
                           lambda p: f"{p.get('name')} · {len(p.get('bullets', []))} bullets",
                           lambda: {"name": "", "tagline": "", "tags": [], "bullets": []},
                           extra=lambda p: [ui.Choice("Bullets", "bullets")])


def _open_in_editor(r: dict) -> dict:
    fd, tmp = tempfile.mkstemp(suffix=".json", prefix="resume-")
    os.close(fd)
    p = Path(tmp)
    p.write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
    editor = os.environ.get("VISUAL") or os.environ.get("EDITOR")
    while True:
        if editor:
            subprocess.call(editor.split() + [str(p)])
        elif os.name == "nt":
            subprocess.call(["notepad", str(p)])
        else:
            system.open_path(p)
            ui.pause("Edit and SAVE the file in your editor, then press any key here…")
        try:
            out = json.loads(p.read_text(encoding="utf-8"))
            p.unlink(missing_ok=True)
            return out
        except json.JSONDecodeError as e:
            ui.err(f"That isn't valid JSON (line {e.lineno}, column {e.colno}: {e.msg}).")
            if not ui.confirm("Open it again to fix?", True):
                p.unlink(missing_ok=True)
                return r


def show_summary(r: dict) -> None:
    r = schema.normalize(r)
    c = r["contact"]
    t = ui.table("Section", "What was found", show_header=False)
    t.add_row("Name", f"[b]{r['name'] or '—'}[/b]  {r['title']}")
    t.add_row("Contact", " · ".join(v for v in (c["email"], c["phone"], c["location"]) if v) or "—")
    t.add_row("Links", " · ".join(v for v in (c["linkedin"], c["github"], c["portfolio"]) if v) or "—")
    t.add_row("Summary", (r["summary"][:150] + ("…" if len(r["summary"]) > 150 else "")) or "—")
    for j in r["experience"]:
        n = len(j["bullets"]) + sum(len(p["bullets"]) for p in j["projects"])
        proj = f", {len(j['projects'])} projects" if j["projects"] else ""
        t.add_row("Experience", f"{j['role'] or '?'} · {j['company'] or '?'} · {j['start']}–{j['end']}  ({n} bullets{proj})")
    for p in r["projects"]:
        t.add_row("Project", f"{p['name']}  {p['link']}")
    t.add_row("Skills", "; ".join(f"{a}: {b[:40]}" for a, b in r["skills"])[:200] or "—")
    for e in r["education"]:
        t.add_row("Education", " · ".join(v for v in (e["degree"], e["school"], e["year"]) if v))
    for e in r["certifications"]:
        t.add_row("Certificate", " · ".join(v for v in (e["name"], e["issuer"], e["year"]) if v))
    ui.console.print(t)


def review(r: dict, flags=None) -> dict | None:
    """Section-by-section editor. Returns the edited resume, or None if cancelled."""
    r = schema.normalize(r)
    while True:
        ui.console.print()
        show_summary(r)
        errors, warns = schema.problems(r)
        for e in errors:
            ui.err(e)
        for w in warns:
            ui.warn(w)
        if flags:
            ui.warn(f"{len(flags)} AI line(s) mention things not found in your file. Check them under 'AI check'.")
        choices = [
            ui.Choice("✓ Looks right, build my resume" if ui.FANCY else "Looks right, build my resume", "done",
                      disabled="fix the errors first" if errors else None),
            ui.Separator(),
            ui.Choice("Name, title & contact", "header"),
            ui.Choice("Summary", "summary"),
            ui.Choice(f"Experience ({len(r['experience'])})", "experience"),
            ui.Choice(f"Projects ({len(r['projects'])})", "projects"),
            ui.Choice(f"Skills ({len(r['skills'])} rows)", "skills"),
            ui.Choice(f"Education ({len(r['education'])}) & certifications ({len(r['certifications'])})", "edu"),
        ]
        if flags:
            choices.append(ui.Choice(f"AI check ({len(flags)} to review)", "flags"))
        choices += [ui.Separator(), ui.Choice("Preview the PDF", "preview"),
                    ui.Choice("Edit everything as JSON in a text editor", "json"), ui.Choice("Cancel", "cancel")]
        a = ui.select("Review the converted resume", choices)
        if a == "done":
            return r
        if a in (ui.BACK, "cancel"):
            if ui.confirm("Stop without saving?"):
                return None
        elif a == "header":
            obj = {"name": r["name"], "title": r["title"], **r["contact"]}
            _edit_fields(obj, [("name", "Name"), ("title", "Title"), ("email", "Email"), ("phone", "Phone"),
                               ("location", "Location"), ("linkedin", "LinkedIn"), ("github", "GitHub"),
                               ("portfolio", "Website")])
            r["name"], r["title"] = obj.pop("name"), obj.pop("title")
            r["contact"].update(obj)
        elif a == "summary":
            r["summary"] = _edit_text("Summary (Esc+Enter to finish)", r["summary"], multiline=True)
        elif a == "experience":
            _edit_list(r["experience"], "job",
                       [("role", "Role"), ("company", "Company"), ("location", "Location"), ("start", "Start"), ("end", "End")],
                       lambda j: f"{j.get('role') or '?'} · {j.get('company') or '?'} · {j.get('start')}–{j.get('end')}",
                       lambda: {"company": "", "role": "", "location": "", "start": "", "end": "Present", "bullets": [], "projects": []},
                       extra=lambda j: [ui.Choice(f"Bullets ({len(j.get('bullets', []))})", "bullets"),
                                        ui.Choice(f"Projects inside this job ({len(j.get('projects', []))})", "projects")])
        elif a == "projects":
            _edit_list(r["projects"], "project",
                       [("name", "Name"), ("link", "Link"), ("description", "Description")],
                       lambda p: f"{p.get('name') or '?'}  {p.get('link') or ''}",
                       lambda: {"name": "", "link": "", "tags": [], "description": "", "bullets": []},
                       extra=lambda p: [ui.Choice(f"Bullets ({len(p.get('bullets', []))})", "bullets")])
        elif a == "skills":
            cur = "\n".join(f"{x}: {y}" for x, y in r["skills"])
            new = ui.text("One row per line as  Label: items   (Esc+Enter to finish)", cur, multiline=True)
            if new is not None:
                rows = []
                for line in new.splitlines():
                    if ":" in line:
                        x, y = line.split(":", 1)
                        rows.append([x.strip(), y.strip()])
                    elif line.strip():
                        rows.append(["Skills", line.strip()])
                r["skills"] = rows
        elif a == "edu":
            which = ui.select("Edit", [ui.Choice("Education", "e"), ui.Choice("Certifications", "c"), ui.Choice("← Back", ui.BACK)])
            if which == "e":
                _edit_list(r["education"], "degree", [("degree", "Degree"), ("school", "School"), ("year", "Year"), ("note", "Note")],
                           lambda e: f"{e.get('degree')} · {e.get('school')} · {e.get('year')}",
                           lambda: {"degree": "", "school": "", "year": "", "note": ""})
            elif which == "c":
                _edit_list(r["certifications"], "certificate", [("name", "Name"), ("issuer", "Issuer"), ("year", "Year"), ("note", "Note")],
                           lambda e: f"{e.get('name')} · {e.get('issuer')} · {e.get('year')}",
                           lambda: {"name": "", "issuer": "", "year": "", "note": ""})
        elif a == "flags":
            keep_bad = ui.checkbox("These lines contain words/numbers not in your file. Tick the ones to KEEP:",
                                   [ui.Choice(f"[{', '.join(toks)[:30]}] {t[:90]}", t) for _, t, toks in flags])
            if keep_bad is not None:
                r = schema.normalize(drop_unsupported(r, [f for f in flags if f[1] not in keep_bad]))
                flags = []
        elif a == "preview":
            out = storage.temp_dir() / "preview" / f"{render.file_stem(r)}.pdf"
            out.parent.mkdir(parents=True, exist_ok=True)
            with ui.console.status("Building preview…"):
                _, pages, _ = render.build(r, out, max_pages=1)
            ui.info(f"Preview: {pages} page(s). Opening…")
            system.open_path(out)
        elif a == "json":
            r = schema.normalize(_open_in_editor(r))
