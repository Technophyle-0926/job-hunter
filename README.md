# Job Hunter

**Job Hunter © 2026 Meet Vishavadia. Source-available, personal use only: see [LICENSE](LICENSE).**

Finds jobs and weekend freelance gigs that match your resume, turns any resume into a clean ATS-friendly
one-page PDF, tailors it for each job, and fills in application forms for you. **You always press Submit
yourself.**

- Works on **macOS and Windows** (Linux too).
- **India first, works worldwide:** choose your country in Settings (job boards, locations and salary format follow it).
- **AI is optional.** With no AI installed it still works, using built-in rules.
- **Private:** everything stays on your computer. No tracking; your data never leaves it.

> Windows support is new in this beta. If something doesn't work, please
> [open an issue](../../issues/new/choose) with the output of `jh doctor --share`.

## Install

Job Hunter is **private: invitation only.** You need:

1. A free **GitHub account**, and an **invitation** from the author. It arrives by email: open it while
   signed in to GitHub and click **Accept**.
2. **Python 3.10 or newer** and **git**. The setup tells you if one is missing.

Then pick **one** of these three ways. All of them install the same thing.

### A. GitHub CLI (easiest on Mac; updates work automatically)

Install the GitHub CLI (https://cli.github.com, or `brew install gh` on a Mac), then:
```bash
gh auth login
gh api repos/meet-vishavadia/job-hunter/contents/install.sh -H "Accept: application/vnd.github.raw" | bash
```
Windows (PowerShell):
```powershell
gh auth login
gh api repos/meet-vishavadia/job-hunter/contents/install.ps1 -H "Accept: application/vnd.github.raw" | Out-String | iex
```

### B. Plain git (easiest on Windows; updates work automatically)

Windows (PowerShell). The first time, a browser window asks you to sign in to GitHub:
```powershell
git clone https://github.com/meet-vishavadia/job-hunter.git $env:USERPROFILE\JobHunter
powershell -ExecutionPolicy Bypass -File $env:USERPROFILE\JobHunter\setup.ps1
```
Mac / Linux:
```bash
git clone https://github.com/meet-vishavadia/job-hunter.git ~/JobHunter && bash ~/JobHunter/setup.sh
```
On a Mac, git asks for a username and password. The password must be a **GitHub token**, not your GitHub
password: create one at github.com → Settings → Developer settings → Personal access tokens → Tokens
(classic) → Generate, and tick **repo**. The Mac keychain remembers it. (Way A or C avoids this.)

### C. GitHub Desktop (no Terminal for the download)

1. Install GitHub Desktop (https://desktop.github.com) and sign in.
2. **File → Clone repository** → choose `meet-vishavadia/job-hunter` → pick a folder → **Clone**.
3. In that folder run `bash setup.sh` (Mac, in Terminal) or right-click `setup.ps1` → **Run with PowerShell**
   (Windows).

To update: in GitHub Desktop click **Fetch origin**, then **Pull**, then run the setup again.

---

The setup creates its own Python environment, downloads the browser it uses for PDFs, offers to add a `jh`
command, and runs a setup check (`jh doctor`). Ways A and B install into `~/JobHunter`
(`%USERPROFILE%\JobHunter` on Windows).

**Update:** `jh update` (ways A and B), or Pull in GitHub Desktop (way C). **Uninstall:** `jh destroy --everything`.
Your profiles are never touched by updates.

## Quick start

1. `jh resume convert "My Resume.pdf"`: creates your profile and a clean one-page resume.
2. `jh`: opens the menu. Choose **Jobs → Find new jobs**, then **Review**.
3. For a job you like, choose **Apply**: you get a tailored resume and cover letter, and the form opens with
   your details filled in. Check everything, then press Submit yourself.

The menu: **↑ / ↓** move · **Space** ticks · **Enter** chooses · **Esc** goes back.

```
› Main menu · Priya Sharma · Backend Developer
 » Jobs: find, review and apply
   Weekend freelance gigs
   Resume: convert, rebuild, edit
   Share matches with someone
   Profiles
   Settings
   Privacy & data
   Stats
   Doctor (check my setup)
   Schedule automatic searches
   Update Job Hunter
   Quit
```

Every menu action is also a command: see **[docs/COMMANDS.md](docs/COMMANDS.md)**.

## Convert your resume (first time)

```bash
jh resume convert "My Resume.pdf"
```

This works with PDF, Word (`.docx`), `.txt`, `.md` or a resume JSON. You can also drag the file into the terminal window.

The steps:

1. **Read and parse.** A built-in parser reads the file; no AI is needed.
2. **Tidy up with AI (optional).** If an AI tool is found (Antigravity `agy`, Claude Code, Gemini CLI, a Gemini API key, or Ollama), it can tidy the result. Every AI line is checked against your file. Anything mentioning a number or name that isn't in your file is flagged for you to keep or drop.
3. **Review.** You review every section in the menu. You can tick bullets to keep, edit fields, or open the whole thing in a text editor.
4. **Save.** It saves a **profile** in `profiles/<name>/` and guesses your country (you confirm):
   - `resume.json`
   - `profile.yaml`: job-search settings guessed from your resume
5. **Build.** It builds the one-page PDF and HTML in the standard format. If the resume doesn't fit on one page, you untick bullets until it does.
6. **ATS check.** It confirms that resume-reading software can read back your name, contact details, headings, companies, dates and degrees.

Options:

- `--no-ai`: use the built-in parser only.
- `--yes`: no questions.
- `--pages 2`: allow two pages.
- `--name NAME`: the profile name to save into.

## What else it does

- **Profiles:** several people, or several target roles, on one computer. Copy, rename, tag, export, delete (with backups).
- **Weekend gigs:** small freelance jobs you can finish on a weekend, with a drafted proposal. It never bids for you.
- **Share with someone:** run it for a friend and give them a web page, text, PDF or import file with their matches.
- **Move to another computer:** `jh data export` makes one password-protected file with all your profiles and
  history; `jh data import FILE` on the new computer restores it. Website logins don't travel: log in again there.
- **Privacy & data:** see everything stored, log out of all sites, clear history, keep data on a USB drive
  (portable mode), or delete everything (`jh destroy`, with a typed code and a countdown).
- **Scheduled searches:** `jh schedule on` searches every morning (it never applies).

## Settings

Under **Settings** in the menu: country, notice period, salary, search phrases, locations, minimum score,
freelance rate, AI helper and job boards. Salary is entered in lakhs per year (LPA) in India and in
thousands per year elsewhere.

Everything else lives in `profiles/<name>/profile.yaml` (your settings) and `config.yaml` (shared defaults).
If a setting is wrong, the error tells you the file, line and column.

## AI (optional)

With `ai.provider: auto`, the first AI tool found is used: Antigravity (`agy`), Claude Code, Gemini CLI, a
Gemini API key (`GEMINI_API_KEY` in `.env`), or Ollama (local). Without one, everything still works with
templates and the built-in parser. AI is only allowed to use facts from your resume, and every AI line in a
converted resume is checked against your file.

## Safety and privacy

- It never clicks Submit, never sends a bid and never sends messages.
- It searches **public** job listings. It never logs in to LinkedIn, Naukri, Indeed or Glassdoor: those open
  in your normal browser. Autofill only runs on company application pages (Greenhouse, Lever, Workday…),
  and you check every field.
- It warns you before applying to the same company and role twice.
- All personal data stays in the Job Hunter folder on your computer and is never uploaded. `jh privacy`
  lists all of it. Sharing only creates files; you decide who gets them.
- You are responsible for following the terms of the websites you use. See [NOTICE](NOTICE).

## Help

- `jh doctor` checks your setup. `jh doctor --share` prints it with names and paths hidden.
- Bugs and ideas: [open an issue](../../issues/new/choose). Code contributions aren't accepted.

## License

Copyright (c) 2026 Meet Vishavadia. All rights reserved. You may install and run Job Hunter for your own job
search (or to help a friend, free). You may not copy, republish, share modified versions, sell it, remove
the credit, or use it to train AI. Full terms: [LICENSE](LICENSE).
