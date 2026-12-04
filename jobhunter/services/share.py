# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Share a profile's matches with the person themselves, in clean readable formats.

Formats (any combination):
  html   one self-contained page: search, sort, "Applied" ticks remembered in their browser
  pdf    the same list, print-friendly
  text   a short numbered summary (for WhatsApp / email)
  pack   a `.jhshare` zip that `jh share import` turns into a profile in another copy of the tool

Never included: saved logins, API keys, AI logs, private notes. Salary expectations, current pay
and notice period are left out unless `include_private` is set. Nothing is ever sent anywhere:
files are written to <data>/share/<name>-<date>/ for the user to pass on.
"""
from __future__ import annotations

import html
import json
import shutil
import sqlite3
import tempfile
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

import yaml

from jobhunter import BUILD_MARK, CREDIT
from jobhunter.core import config, db, files, storage
from jobhunter.features.jobs import JOB_BOARD_HOSTS, pick_url
from jobhunter.features.resume import render, schema
from jobhunter.services import profiles

PACK_FORMAT = 1
PACK_SUFFIX = ".jhshare"
PRIVATE_KEYS = ("current_ctc_lpa", "expected_ctc_lpa", "notice_period_days")
NEVER_SHARE = {"answers.md", "ai_raw.txt", "ai_prompt.txt", "ai_schema.json", "resume.json", "NOTES.md"}
FORMATS = ("html", "pdf", "text", "pack")


class ShareError(Exception):
    pass


@dataclass
class ShareOptions:
    profile: str
    job_ids: list[int] | None = None          # exact jobs; None = use the filters below
    statuses: tuple[str, ...] = ("new", "later")
    min_score: int | None = None              # None = the profile's filters.min_score
    days: int | None = None                   # only jobs first seen in the last N days
    limit: int = 30
    gigs: bool = False
    gig_ids: list[int] | None = None
    gig_limit: int = 15
    resume: bool = True
    packs: bool = True                        # tailored resume + cover letter already made for a job
    formats: tuple[str, ...] = ("html", "text")
    include_private: bool = False


@dataclass
class ShareResult:
    folder: Path
    files: list[Path] = field(default_factory=list)
    text: str = ""
    zip_path: Path | None = None
    jobs: int = 0
    gigs: int = 0


# ------------------------------------------------------------------ selecting
def select_jobs(cfg: dict, o: ShareOptions) -> list[sqlite3.Row]:
    con = db.connect(cfg["_profile"])
    if o.job_ids:
        marks = ",".join("?" * len(o.job_ids))
        return con.execute(f"SELECT rowid AS id, * FROM jobs WHERE rowid IN ({marks}) ORDER BY score DESC",
                           o.job_ids).fetchall()
    ms = cfg["filters"]["min_score"] if o.min_score is None else o.min_score
    sql = f"SELECT rowid AS id, * FROM jobs WHERE status IN ({','.join('?' * len(o.statuses))}) AND score >= ?"
    params: list = [*o.statuses, ms]
    if o.days:
        sql += " AND first_seen >= ?"
        params.append((datetime.now() - timedelta(days=o.days)).isoformat(timespec="seconds"))
    sql += " ORDER BY score DESC, first_seen DESC LIMIT ?"
    params.append(o.limit)
    return con.execute(sql, params).fetchall()


def select_gigs(cfg: dict, o: ShareOptions) -> list[sqlite3.Row]:
    if not o.gigs:
        return []
    con = db.connect(cfg["_profile"])
    if o.gig_ids:
        marks = ",".join("?" * len(o.gig_ids))
        return con.execute(f"SELECT rowid AS id, * FROM gigs WHERE rowid IN ({marks}) ORDER BY score DESC",
                           o.gig_ids).fetchall()
    return con.execute("SELECT rowid AS id, * FROM gigs WHERE status IN ('new','later') AND score >= ? "
                       "ORDER BY score DESC, posted DESC LIMIT ?",
                       (cfg["freelance"]["min_score"], o.gig_limit)).fetchall()


def how_to_apply(job: dict) -> tuple[str, str]:
    """(url to use, one-line instruction)."""
    url = pick_url(job) or job.get("url") or ""
    host = urlparse(url).netloc.lower()
    if any(h in host for h in JOB_BOARD_HOSTS):
        return url, "Apply on the job site (log in there). Attach the resume PDF."
    return url, "Company application page: attach the resume (and cover letter) PDF and fill in the form."


def pack_folder(prof: storage.Profile, job_id: int) -> Path | None:
    hits = sorted((prof.out / "applications").glob(f"{job_id:04d}-*")) if (prof.out / "applications").exists() else []
    return hits[0] if hits else None


# ------------------------------------------------------------------ building
def build(o: ShareOptions) -> ShareResult:
    unknown = [f for f in o.formats if f not in FORMATS]
    if unknown or not o.formats:
        raise ShareError(f"Formats must be some of: {', '.join(FORMATS)}.")
    prof = storage.Profile(o.profile)
    if not prof.exists():
        raise ShareError(f"No profile called '{o.profile}'.")
    cfg = config.load(prof)
    resume = schema.normalize(json.loads(prof.resume.read_text(encoding="utf-8"))) if prof.resume.exists() else \
        schema.normalize({})
    jobs = [dict(r) for r in select_jobs(cfg, o)]
    gigs = [dict(r) for r in select_gigs(cfg, o)]
    if not jobs and not gigs and not o.resume:
        raise ShareError("Nothing to share: no jobs or gigs match, and the resume isn't included.")

    folder = storage.share_dir() / f"{o.profile}-{date.today():%Y-%m-%d}"
    n = 2
    while folder.exists():
        folder = storage.share_dir() / f"{o.profile}-{date.today():%Y-%m-%d}-{n}"
        n += 1
    folder.mkdir(parents=True)
    res = ShareResult(folder=folder, jobs=len(jobs), gigs=len(gigs))
    stem = render.file_stem(resume)

    # attached files (resume, per-job packs) go in files/, referenced by relative links
    attached: dict = {"resume": [], "jobs": {}}
    if o.resume:
        built = sorted(prof.out.glob("*_Resume.pdf")) if prof.out.exists() else []
        if built:
            for f in (built[0], built[0].with_suffix(".html")):
                if f.exists():
                    files.copy(f, folder / "files" / f.name)
                    attached["resume"].append(f"files/{f.name}")
    if o.packs:
        for j in jobs:
            src = pack_folder(prof, j["id"])
            if not src:
                continue
            links = []
            for f in sorted(src.iterdir()):
                if f.suffix.lower() == ".pdf" and f.name not in NEVER_SHARE:
                    files.copy(f, folder / "files" / src.name / f.name)
                    links.append(f"files/{src.name}/{f.name}")
            if links:
                attached["jobs"][j["id"]] = links

    title = f"Jobs for {resume['name'] or o.profile}"
    if "html" in o.formats or "pdf" in o.formats:
        page = render_page(title, resume, jobs, gigs, attached)
        if "html" in o.formats:
            p = folder / f"{stem}_Jobs.html"
            p.write_text(page, encoding="utf-8")
            res.files.append(p)
        if "pdf" in o.formats:
            p = folder / f"{stem}_Jobs.pdf"
            with render.Renderer() as rd:
                rd.pdf(page.replace('<body>', '<body class="print">', 1), p)
            p.with_suffix(".html").unlink(missing_ok=True)
            if "html" in o.formats:  # the renderer wrote the print copy over the html; write it back
                (folder / f"{stem}_Jobs.html").write_text(page, encoding="utf-8")
            res.files.append(p)
    res.text = text_summary(resume, jobs, gigs)
    if "text" in o.formats:
        p = folder / f"{stem}_Jobs.txt"
        p.write_text(res.text, encoding="utf-8")
        res.files.append(p)
    if "pack" in o.formats:
        res.files.append(write_pack(folder / f"{stem}{PACK_SUFFIX}", o, prof, resume, jobs, gigs, attached, folder))
    res.files += [folder / a for a in attached["resume"]]
    res.zip_path = files.zip_paths([(folder, folder.name)], storage.share_dir() / f"{folder.name}.zip")
    return res


def _reasons(raw: str | None) -> list[tuple[str, bool]]:
    out = []
    for x in (raw or "").split("; "):
        if x:
            out.append((x, not ("-" in x.split()[-1] or "FLAG" in x)))
    return out


CSS = """
:root{--ink:#1d2330;--muted:#5b6475;--line:#e3e7ee;--accent:#2457a6;--good:#17804a;--bg:#f6f8fb}
*{box-sizing:border-box}body{margin:0;font:15px/1.45 -apple-system,Segoe UI,Roboto,Arial,sans-serif;color:var(--ink);background:var(--bg)}
header{background:#fff;border-bottom:1px solid var(--line);padding:22px 20px}
h1{margin:0 0 4px;font-size:22px}.sub{color:var(--muted)}
main{max-width:920px;margin:0 auto;padding:16px}
.bar{display:flex;gap:8px;flex-wrap:wrap;margin:6px 0 14px}
.bar input,.bar select{padding:8px 10px;border:1px solid var(--line);border-radius:8px;font:inherit;background:#fff}
.bar input{flex:1;min-width:200px}
h2{font-size:17px;margin:22px 0 8px}
.card{background:#fff;border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin:10px 0}
.card.done{opacity:.55}
.top{display:flex;gap:10px;align-items:flex-start;justify-content:space-between}
.t{font-weight:600;font-size:16px;color:var(--accent);text-decoration:none}
.meta{color:var(--muted);font-size:13px;margin-top:2px}
.score{min-width:46px;text-align:center;font-weight:700;border-radius:8px;padding:4px 6px;background:#eaf1fb;color:var(--accent)}
.chips{margin:8px 0 4px}.chip{display:inline-block;font-size:12px;border-radius:20px;padding:2px 8px;margin:2px 4px 2px 0;background:#eef7f1;color:var(--good)}
.chip.neg{background:#f3f3f3;color:#777}
.how{font-size:13px;margin-top:6px}.how a{color:var(--accent)}
.row{display:flex;gap:14px;align-items:center;flex-wrap:wrap;margin-top:8px;font-size:13px}
.files a{margin-right:10px}
label.ap{cursor:pointer;user-select:none}
.note{background:#fff;border:1px solid var(--line);border-radius:10px;padding:12px 16px;color:var(--muted);font-size:13px}
footer{color:var(--muted);font-size:12px;text-align:center;padding:24px}
body.print{background:#fff;font-size:11.5px}body.print .bar,body.print label.ap{display:none}
body.print .card{break-inside:avoid;padding:8px 10px;margin:6px 0}body.print header{padding:10px 0}
@media print{.bar,label.ap{display:none}.card{break-inside:avoid}}
"""

JS = """
const key='jh-share-'+document.body.dataset.id;
const done=new Set(JSON.parse(localStorage.getItem(key)||'[]'));
function paint(){document.querySelectorAll('.card[data-k]').forEach(c=>{const on=done.has(c.dataset.k);
 c.classList.toggle('done',on);const b=c.querySelector('input[type=checkbox]');if(b)b.checked=on;});filter();}
document.querySelectorAll('.card[data-k] input[type=checkbox]').forEach(b=>b.addEventListener('change',e=>{
 const k=e.target.closest('.card').dataset.k;e.target.checked?done.add(k):done.delete(k);
 localStorage.setItem(key,JSON.stringify([...done]));paint();}));
function filter(){const q=(document.getElementById('q').value||'').toLowerCase();const hide=document.getElementById('h').checked;
 document.querySelectorAll('.card[data-k]').forEach(c=>{c.style.display=(c.innerText.toLowerCase().includes(q)&&!(hide&&done.has(c.dataset.k)))?'':'none';});}
function sortBy(v){document.querySelectorAll('.list').forEach(l=>{[...l.children].sort((a,b)=>v==='score'?b.dataset.s-a.dataset.s:
 v==='date'?(b.dataset.d||'').localeCompare(a.dataset.d||''):(a.dataset.c||'').localeCompare(b.dataset.c||'')).forEach(x=>l.appendChild(x));});}
document.getElementById('q').addEventListener('input',filter);document.getElementById('h').addEventListener('change',filter);
document.getElementById('s').addEventListener('change',e=>sortBy(e.target.value));paint();
"""


def render_page(title: str, resume: dict, jobs: list[dict], gigs: list[dict], attached: dict) -> str:
    e = lambda v: html.escape(str(v or ""))  # noqa: E731
    share_id = datetime.now().strftime("%Y%m%d%H%M%S")
    cards = []
    for j in jobs:
        url, how = how_to_apply(j)
        chips = "".join(f'<span class="chip{"" if good else " neg"}">{e(x)}</span>' for x, good in _reasons(j["reasons"]))
        meta = " · ".join(x for x in [e(j["company"]), e(j["location"]), f"exp {e(j['experience'])}" if j["experience"] else "",
                                      f"posted {e((j['date_posted'] or '')[:10])}" if j["date_posted"] else "",
                                      e(j["salary"]), e(j["site"])] if x)
        fl = "".join(f'<a href="{e(a)}">{e(Path(a).name)}</a>' for a in attached["jobs"].get(j["id"], []))
        cards.append(
            f'<div class="card" data-k="j{j["id"]}" data-s="{j["score"] or 0}" data-d="{e(j["date_posted"] or j["first_seen"])}"'
            f' data-c="{e(j["company"])}"><div class="top"><div><a class="t" href="{e(url)}" target="_blank" rel="noopener">'
            f'{e(j["title"])}</a><div class="meta">{meta}</div></div><div class="score" title="match score">{j["score"]}</div></div>'
            f'<div class="chips">{chips}</div><div class="how">{e(how)} <a href="{e(url)}" target="_blank" rel="noopener">Open ↗</a></div>'
            f'<div class="row">{f"<span class=files>Prepared files: {fl}</span>" if fl else ""}'
            f'<label class="ap"><input type="checkbox"> Applied</label></div></div>')
    gig_cards = []
    for g in gigs:
        chips = "".join(f'<span class="chip{"" if good else " neg"}">{e(x)}</span>' for x, good in _reasons(g["reasons"]))
        meta = " · ".join(x for x in [e(g["platform"]), e(g["kind"]), f"budget {e(g['budget'])}" if g["budget"] else "",
                                      f"{g['bids']} bids" if g["bids"] is not None else "",
                                      f"posted {e((g['posted'] or '')[:10])}"] if x)
        gig_cards.append(
            f'<div class="card" data-k="g{g["id"]}" data-s="{g["score"] or 0}" data-d="{e(g["posted"])}" data-c="{e(g["platform"])}">'
            f'<div class="top"><div><a class="t" href="{e(g["url"])}" target="_blank" rel="noopener">{e(g["title"])}</a>'
            f'<div class="meta">{meta}</div></div><div class="score">{g["score"]}</div></div><div class="chips">{chips}</div>'
            f'<div class="how">Send a proposal on {e(g["platform"])}. Keep all messages and payment on the platform.</div>'
            f'<div class="row"><label class="ap"><input type="checkbox"> Proposal sent</label></div></div>')
    res_links = " ".join(f'<a href="{e(a)}">{e(Path(a).name)}</a>' for a in attached["resume"])
    sub = " · ".join(x for x in [e(resume["title"]), f"prepared {date.today():%d %b %Y}",
                                 f"{len(jobs)} jobs" if jobs else "", f"{len(gigs)} weekend gigs" if gigs else ""] if x)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="generator" content="{CREDIT} ({BUILD_MARK})">
<title>{e(title)}</title><style>{CSS}</style></head><body data-id="{share_id}">
<header><main style="padding:0"><h1>{e(title)}</h1><div class="sub">{sub}</div></main></header><main>
<div class="note">Each job has a <b>match score</b> (0–100) based on the resume: higher is a better fit. The green tags say why.
Tick <b>Applied</b> to keep track: ticks are saved in this browser only.{f" Resume: {res_links}" if res_links else ""}</div>
<div class="bar"><input id="q" placeholder="Search title, company, city…"><select id="s"><option value="score">Best match first</option>
<option value="date">Newest first</option><option value="company">Company A–Z</option></select>
<label class="ap" style="align-self:center"><input type="checkbox" id="h"> Hide applied</label></div>
{f'<h2>Jobs ({len(jobs)})</h2><div class="list">{"".join(cards)}</div>' if jobs else ""}
{f'<h2>Weekend freelance gigs ({len(gigs)})</h2><div class="list">{"".join(gig_cards)}</div>' if gigs else ""}
<h2>How to apply</h2><div class="note">
<b>Job sites</b> (LinkedIn, Naukri, Indeed, Glassdoor…): open the link, log in, apply there and attach the resume PDF.<br>
<b>Company pages</b>: attach the resume (and the cover letter when there is one) and fill in the form. Check every field before you submit.<br>
<b>Have Job Hunter installed?</b> Import the <code>.jhshare</code> file with <code>jh share import FILE</code> and use <code>jh jobs apply ID</code> for tailored files and form filling.</div>
</main><footer>Made with {CREDIT} · links open the original postings</footer><script>{JS}</script></body></html>"""


def text_summary(resume: dict, jobs: list[dict], gigs: list[dict]) -> str:
    who = resume["name"] or "you"
    lines = [f"Jobs for {who}" + (f" ({resume['title']})" if resume["title"] else "") + f", {date.today():%d %b %Y}", ""]
    for i, j in enumerate(jobs, 1):
        url, _ = how_to_apply(j)
        lines.append(f"{i}. {j['title']} at {j['company']}" + (f", {j['location']}" if j["location"] else "")
                     + f" (match {j['score']})")
        lines.append(f"   {url}")
    if gigs:
        lines += ["", "Weekend freelance gigs:"]
        for i, g in enumerate(gigs, 1):
            lines.append(f"{i}. {g['title']} ({g['platform']}, {g['budget'] or 'budget n/a'})")
            lines.append(f"   {g['url']}")
    lines += ["", "Apply on each site with your resume PDF. Higher match = better fit."]
    return "\n".join(lines)


def _public_settings(prof: storage.Profile, include_private: bool) -> str:
    data = yaml.safe_load(prof.settings.read_text(encoding="utf-8")) if prof.settings.exists() else {}
    data = data or {}
    if not include_private:
        for k in PRIVATE_KEYS:
            (data.get("profile") or {}).pop(k, None)
    data.pop("ai", None)  # this computer's AI setup isn't theirs
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=110)


def write_pack(path: Path, o: ShareOptions, prof: storage.Profile, resume: dict, jobs, gigs, attached, folder) -> Path:
    tmp = Path(tempfile.mkdtemp())
    try:
        manifest = {"format": PACK_FORMAT, "kind": "share", "person": resume["name"], "from_profile": o.profile,
                    "created": datetime.now().isoformat(timespec="seconds"), "jobs": len(jobs), "gigs": len(gigs),
                    "private_included": o.include_private}
        (tmp / profiles.MANIFEST).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        (tmp / "resume.json").write_text(json.dumps(resume, indent=2, ensure_ascii=False), encoding="utf-8")
        (tmp / "profile.yaml").write_text(_public_settings(prof, o.include_private), encoding="utf-8")
        keep_job = [k for k in ("key", *db.JOB_FIELDS, "tier", "score", "reasons", "first_seen")]
        (tmp / "jobs.json").write_text(json.dumps([{k: j.get(k) for k in keep_job} for j in jobs], indent=1,
                                                  ensure_ascii=False), encoding="utf-8")
        (tmp / "gigs.json").write_text(json.dumps([{k: v for k, v in g.items() if k not in ("id", "status", "notes",
                                                                                            "updated_at")}
                                                   for g in gigs], indent=1, ensure_ascii=False), encoding="utf-8")
        items = [(tmp / n, n) for n in (profiles.MANIFEST, "resume.json", "profile.yaml", "jobs.json", "gigs.json")]
        if (folder / "files").exists():
            items.append((folder / "files", "files"))
        return files.zip_paths(items, path)
    finally:
        files.remove(tmp)


# ------------------------------------------------------------------ importing a pack
@dataclass
class ImportResult:
    profile: storage.Profile
    created: bool
    jobs_added: int
    gigs_added: int


def import_pack(path: Path, into: str | None = None, name: str = "") -> ImportResult:
    path = Path(path)
    m = profiles.read_manifest(path)
    if m.get("kind") != "share":
        raise ShareError("This is a profile export, not a share pack. Use `jh profile import` for it.")
    tmp = Path(tempfile.mkdtemp())
    try:
        files.safe_extract(path, tmp)
        resume = json.loads((tmp / "resume.json").read_text(encoding="utf-8"))
        created = into is None
        if created:
            slug = profiles.check_new_name(name) if name else profiles.unique_name((m.get("person") or "shared").split()[0])
            settings = (tmp / "profile.yaml").read_text(encoding="utf-8") if (tmp / "profile.yaml").exists() else \
                profiles.profile_yaml(resume, (profiles.primary_candidates(resume) or [""])[0])
            prof = profiles.save(slug, resume, settings)
        else:
            prof = storage.Profile(into)
            if not prof.exists():
                raise ShareError(f"No profile called '{into}'.")
        con = db.connect(prof)
        jobs_added = gigs_added = 0
        jcols = {r[1] for r in con.execute("PRAGMA table_info(jobs)")}
        for j in json.loads((tmp / "jobs.json").read_text(encoding="utf-8")):
            row = {k: v for k, v in j.items() if k in jcols}
            row.update(status="new", updated_at=db.now_iso())
            cur = con.execute(f"INSERT OR IGNORE INTO jobs ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})",
                              list(row.values()))
            jobs_added += cur.rowcount
        gcols = {r[1] for r in con.execute("PRAGMA table_info(gigs)")}
        for g in json.loads((tmp / "gigs.json").read_text(encoding="utf-8")):
            row = {k: v for k, v in g.items() if k in gcols}
            row.update(status="new", updated_at=db.now_iso())
            cur = con.execute(f"INSERT OR IGNORE INTO gigs ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})",
                              list(row.values()))
            gigs_added += cur.rowcount
        con.commit()
        con.close()
        if (tmp / "files").exists():
            dest = prof.out / "shared" / f"{date.today():%Y-%m-%d}"
            files.copy(tmp / "files", dest)
        return ImportResult(prof, created, jobs_added, gigs_added)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
