# Architecture

Job Hunter is one Python package, `jobhunter/`, split into four layers. Each layer may only import
the layers **below** it. `tests/test_architecture.py` enforces this.

```
interface   cli.py, menus/*, ui.py, confirm.py      ← what the user sees: prompts, tables, colours
   │
services    profiles, backup, privacy, portable,    ← use cases: plain functions that return results
   │        destroy, share, transfer, update,           or raise errors; no printing, no prompts
   │        schedule, doctor, shortcut
   │
features    jobs, gigs, ai, templates, resume/*     ← the domain: scoring, fetching, resume parsing
   │                                                    and rendering, AI helpers
core        storage, config, regions, db, files,    ← paths, settings (with country defaults), database,
            system                                     file and OS helpers
```

## Rules

1. **Imports point down only.** `core` imports nothing from the other layers; `services` never imports
   `interface`.
2. **Services don't talk to the user.** They take arguments, return dataclasses (`ProfileInfo`,
   `ShareResult`, `Report`, …) and raise a typed error (`ProfileError`, `ShareError`, `MoveError`,
   `InUse`, `ScheduleError`, `DataNotConnected`). The menu and the CLI decide how to show them.
3. **The menu and the CLI share code.** A CLI command either calls a service directly or calls the same
   `*_flow` function the menu uses, so both behave the same.
4. **Every path comes from `core/storage.py`.** Nothing builds `profiles/...` paths by hand. This is
   what lets portable mode move the data, and lets the privacy tools find all of it.
5. **Dangerous actions are two-step.** A service builds a plan (`destroy.plan`) that the interface
   shows; nothing is deleted until the user confirms. Confirmation helpers live in
   `interface/confirm.py` and refuse to run without an interactive terminal.

## Data location

| | |
|---|---|
| `APP` | The tool folder (code, `config.yaml`, `.venv`). It holds no personal data. |
| data folder | `profiles/`, `.jh-state.json`, `logs/`, `.env`, `backups/`, `share/` (`storage.DATA_ITEMS`) |

How the data folder is found, first match wins:

1. `JH_DATA` environment variable (the tests use it, so they never see real data).
2. `APP/.jh-location`, a one-line pointer written by `jh data move PATH` (portable mode). If that
   folder is missing (drive unplugged), `storage.DataNotConnected` is raised.
3. `APP` itself.

Temporary files go to `<system temp>/jobhunter/`.

## Settings layers

`config.load()` merges, later wins: `config.yaml` (shared defaults) → the country's defaults from
`core/regions.py` (job boards, Indeed/Glassdoor country, locations) → `profiles/<name>/profile.yaml`.

## Outside the package

| Path | Purpose |
|---|---|
| `scripts/guard.py` | Personal-data guard (tests + pre-commit hook) |
| `scripts/headers.py` | Copyright header check / `--fix` |
| `scripts/check.py` | All checks before a push; `--install-hook` |
| `scripts/release.py` | Local GitHub release (zip + SHA256SUMS + `gh release create`) |
| `install.sh`, `install.ps1` | One-line installers (clone or update, then `setup.*`) |
| `setup.sh`, `setup.ps1` | venv, pinned dependencies (`constraints.txt`), Chromium, optional `jh` shortcut |

## Where to put new code

| You're adding… | Put it in |
|---|---|
| a new path or data file | `core/storage.py` (and `DATA_ITEMS` if it is personal data; and `services/transfer.py` if it should move between computers) |
| a new country | `core/regions.py` (`REGIONS`) |
| a job board, a scoring rule, a resume change | `features/` |
| a new action that changes data | a function in `services/`, plus a menu flow and a CLI command that call it |
| a prompt, table or confirmation | `interface/` |

Personal data must never go into the repo. `.gitignore` covers every `DATA_ITEMS` entry; if you add
one, add it there too, and to `privacy.inventory()` so "What's stored" and panic delete know about it.

## Legacy exceptions

`features/jobs.py`, `features/gigs.py` and `features/ai.py` came from version 1 (the author's private, unpublished tool) and still print progress
and ask a few questions through `interface.ui` (for example during `apply`). They are listed in
`tests/test_architecture.py`. Move their prompts into `interface/menus/` when touching them; don't
add new exceptions.

## Tests

- `tests/conftest.py` points `JH_DATA` at a temporary folder and switches off every system side
  effect (crontab / Task Scheduler, the `jh` shortcut, the clipboard) for every test.
- `fake_tool` gives destroy and portable tests a throwaway tool folder.
- Fixtures are fake people only (`tests/fixtures/`).
- `pytest -m slow` runs the tests that need Chromium (PDF building).
- `tests/test_repo_guard.py` fails if any tracked file holds personal data or lacks the copyright header.
