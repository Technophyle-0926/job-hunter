# Job Hunter: all commands

Everything in the menu (`jh`) is also a command. Add `--help` to any of them for every option.

**Jobs**

| Command | What it does |
|---|---|
| `jh jobs fetch` | Search the job boards (`--sites naukri,linkedin`) |
| `jh jobs review` | Go through new jobs one by one: apply, open, later, skip |
| `jh jobs pick` | Tick several jobs, then act on all of them |
| `jh jobs apply ID` | Tailored resume and cover letter, then opens the form and fills it in |
| `jh jobs track` | Your applications and follow-ups (applied 7+ days ago) |
| `jh jobs mark ID interview` | Change a job's status |
| `jh jobs report` | HTML table of all matches |
| `jh jobs rescore` | Re-score after changing settings |

How far back a fetch looks is set in **Settings → Only jobs posted within** (and **Only gigs posted within**):
24 hours, 3 days (default), 7, 14 or 30 days, or Custom (days like `5`, or hours like `12h`, up to 90 days).
It applies from the next fetch; jobs already in your list stay.

**Weekend gigs**

| Command | What it does |
|---|---|
| `jh gigs fetch` | Weekend-sized gigs from Freelancer.com and Remotive |
| `jh gigs review` | Go through gigs one by one; writes a proposal and copies it to the clipboard |
| `jh gigs open` | Opens saved Upwork, Fiverr and Freelancer searches in your browser |
| `jh gigs fiverr` | Drafts Fiverr gig listings |

**Resume**

| Command | What it does |
|---|---|
| `jh resume build` | Rebuild your PDF and HTML from `resume.json` |
| `jh resume edit` | Edit your resume section by section |
| `jh resume check FILE.pdf` | Run the ATS check on any PDF |

**Profiles**

Each person (or each set of target roles) is a profile. In the menu: **Profiles**.

| Command | What it does |
|---|---|
| `jh profile list` | All profiles with jobs, applications, last used and size (● = active) |
| `jh profile use NAME` | Switch the active profile |
| `jh -p NAME jobs review` | Use another profile for one command |
| `jh profile new FILE` / `jh profile blank` | New profile from a resume file, or from a short form |
| `jh profile copy SRC DST` | Duplicate a profile, e.g. to target different roles (`--history`, `--logins` to copy those too) |
| `jh profile rename OLD NEW` | Rename (a backup is kept) |
| `jh profile tag NAME "Flutter roles"` | A short note shown in lists |
| `jh profile delete NAME` | Asks you to type the name; offers a backup first |
| `jh profile export NAME` / `jh profile import FILE` | Move a profile between computers as a zip (logins only with `--logins`) |
| `jh profile import ../job-hunter` | Bring over a v1 setup |
| `jh profile help-someone` | Guided: their resume, then a job search, then share the results, then remove their data |

Backups: deleting, renaming or clearing a profile first saves a zip in `backups/` (the last 3 per profile
are kept). Saved website logins are never put in backups.

**Share with someone**

Run Job Hunter for a friend, then give them a clean list they can apply from.

| Command | What it does |
|---|---|
| `jh share` | Step by step: which jobs (best matches or ticked), gigs, resume, formats, preview |
| `jh share -p NAME --top 20 --format html,text,pdf,pack` | The same with no questions |
| `jh share import FILE.jhshare` | Turn a share pack into a profile (`--into NAME` merges into an existing one) |

Formats, all written to `share/<profile>-<date>/` plus one zip of everything:

- **Web page** (`.html`): works offline on any phone or computer; search, sort and "Applied" ticks that
  are remembered in that browser.
- **Text** (`.txt`): short list for WhatsApp or email; also copied to the clipboard.
- **PDF**: for printing or email.
- **Import pack** (`.jhshare`): for someone who also has Job Hunter.

Their resume and any tailored resumes or cover letters already made are included as PDFs (untick to leave
them out). **Never included:** saved logins, API keys, AI logs, private notes and answer sheets. Salary
and notice period are left out unless you tick them. Nothing is sent: you pass the files on yourself.

**Privacy & data**

| Command | What it does |
|---|---|
| `jh privacy` | Lists everything stored on this computer, with sizes |
| `jh reset --logins` | Log out of all websites (delete saved logins) |
| `jh reset --history NAME` | Clear a profile's jobs, gigs and applications; keeps the resume |
| `jh data where` / `jh data move PATH` / `jh data move --back` | Portable mode: keep all personal data on a USB drive or another folder |
| `jh data export` / `jh data import FILE` | Move to another computer in one password-protected file (see the README) |
| `jh destroy` (or `jh panic`) | Panic delete; see below |

You'll be warned if the data is in a cloud-synced folder (iCloud, OneDrive, Dropbox, Google Drive),
because deleting it here may not delete the cloud copy.

**Panic delete** (for example before handing back a work laptop):

- `jh destroy --keep-tool`: delete all data, keep the tool (like a fresh install).
- `jh destroy --everything`: delete all data **and** the tool folder, the `jh` shortcut and its
  scheduled tasks. `--playwright` also deletes the shared browser download.
- `--dry-run` shows exactly what would be deleted and deletes nothing.

To confirm you must type a random code (e.g. `DESTROY 4821`), then a 5-second countdown runs; any key
cancels. It only works in an interactive terminal, so no script or schedule can trigger it. It is a normal
delete: it can't remove copies in backups, cloud folders, files you already sent, or company monitoring.

**Setup and scheduling**

| Command | What it does |
|---|---|
| `jh doctor` | Checks Python, packages, the browser, AI tools, settings and the database |
| `jh doctor --share` | The same report with names and paths hidden, for bug reports |
| `jh update` | Get the latest version (`--check` only tells you if there is one). Your data isn't touched. |
| `jh schedule on` | Daily job search at 09:30, gig search Friday 19:00 and Saturday 08:00. Uses cron on Mac and Task Scheduler on Windows. It only searches; it never applies. |

