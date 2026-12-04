# Contributing

Job Hunter is source-available, not open source (see [LICENSE](LICENSE)). **Code contributions and pull
requests are not accepted.** Bug reports and ideas are welcome as
[issues](../../issues/new/choose): please include the output of `jh doctor --share`.

The rest of this page is for the maintainer.

## Development setup

```bash
bash setup.sh                         # or setup.ps1 on Windows
python scripts/check.py --install-hook  # pre-commit: personal-data guard + copyright headers
```

## Before every push

```bash
.venv/bin/python scripts/check.py     # guard, headers, pyflakes, all tests (--fast skips PDF tests)
```

There are no GitHub Actions on purpose: checks run locally.

## Rules

- Read [ARCHITECTURE.md](ARCHITECTURE.md): the layer rule, where new code goes, and where data lives.
- New source files need the copyright header: `python scripts/headers.py --fix`.
- Never commit personal data. `scripts/guard.py` blocks real emails, phone numbers, keys, salary values
  and personal-data folders; add extra private words to the git-ignored `.private-words`.
- Test files use fake people only (`tests/fixtures/`).
- Anything new must work on macOS and Windows.
- Keep it semi-automatic: never auto-submit, never automate logged-in job-board sessions.

## Releasing

See [docs/ADMIN.md](docs/ADMIN.md).
