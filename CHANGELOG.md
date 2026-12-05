# Changelog

Public releases start at 2.0.0. Version 1 was the author's private tool, never published; version 2
is the public version rebuilt from it. See "Why it starts at version 2" in the README.

## 2.0.0 (2026-12-05)

First stable release. Tested on macOS and Windows.

- Windows: setup finds the right Python (3.11+) even with several installed, rebuilds an old `.venv`,
  and stops with a clear message if a step fails.
- Settings: "Only jobs posted within" and "Only gigs posted within" (24 hours to 30 days, or a custom
  number of days or hours) so fetches skip older openings.

## 2.0.0-beta.1 (2026-12-04)

First public release (beta: Windows is not fully tested yet).

- `jh` command with arrow-key menus on macOS and Windows; every action also a plain command.
- Resume converter: PDF, DOCX, TXT, MD or JSON to a clean one-page ATS-friendly PDF and HTML, with no AI
  needed; optional AI tidy-up with a fact check against your file.
- Job search, scoring, review, tailored resume and cover letter, autofill on company application pages
  (you always press Submit).
- Weekend freelance gigs with drafted proposals.
- Country setting: India by default; job boards, locations and salary format for other countries.
- Profiles: create, copy, rename, tag, export, import, delete with backups; "Help someone else" flow.
- Share matches as a web page, text, PDF or import pack.
- Privacy & data: inventory, log out of all sites, clear history, portable mode, panic delete.
- Move to another computer: `jh data export` / `jh data import` (AES-256 encrypted file).
- `jh update`, `jh doctor --share`, one-line installers.
