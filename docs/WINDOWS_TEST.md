# Windows test checklist (before each release)

Use fake data only (e.g. `tests/fixtures/alex_kim.txt`). Tick each item; note anything odd in an issue.

## Install
- [ ] `irm https://raw.githubusercontent.com/Technophyle-0926/job-hunter/main/install.ps1 | iex` in PowerShell (no sign-in)
- [ ] If Git or Python is missing, the winget offer works (or the manual link is shown)
- [ ] The "add `jh` to PATH" question works; a new terminal runs `jh`
- [ ] `jh doctor` is all OK (Chromium found)

## Everyday use
- [ ] `jh` menu: arrows, Space, Enter, Esc all work; no garbled characters
- [ ] `jh resume convert tests\fixtures\alex_kim.txt --no-ai` builds a PDF that opens
- [ ] Settings → Country: change to United States and back to India
- [ ] `jh jobs fetch` finds jobs; `jh jobs review` works
- [ ] Copy to clipboard (gig proposal or share text) pastes correctly, including ₹ and emojis
- [ ] `jh share --top 5 --format html,text,pdf,pack` creates the files; the web page opens
- [ ] `jh schedule on`: tasks appear in Task Scheduler (`JobHunter-…`); `jh schedule off` removes them

## Data
- [ ] `jh data export` then `jh data import` (into another folder: set `JH_DIR` for a second install)
- [ ] `jh data move D:\JobHunterData` and `jh data move --back`
- [ ] `jh update --check`

## Delete (on a throwaway install with fake profiles only)
- [ ] `jh destroy --keep-tool --dry-run` lists the right things
- [ ] `jh destroy --keep-tool`: wrong code cancels; a key during the countdown cancels; correct code deletes the data
- [ ] `jh destroy --everything`: the tool folder is gone after `jh` exits; the PATH entry is removed
