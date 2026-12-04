# Maintainer guide

Only the owner needs this page.

## Where it lives

`github.com/Technophyle-0926/job-hunter`: **public**, on your personal account. (On 2026-12-04 it was
briefly private in an organization, `meet-vishavadia`, then moved back here and made public; the
organization was then deleted.)

| Setting | Value |
|---|---|
| Visibility | Public, no collaborators (anyone can install it; nobody needs an invitation) |
| Pull requests | Collaborators only, so nobody else can open one |
| Issues | On, with the bug and idea forms (blank issues off) |
| Wiki, Projects, Discussions | Off |
| Rulesets | `protect-main`: blocks deleting `main`, force pushes, and **any update to `main`** (pushes and merges). `protect-tags`: blocks deleting or moving `v*` tags. Bypass: repository admin (you) only. |
| Secret scanning + push protection | On |
| Dependabot alerts | On (no automatic pull requests, no Actions) |
| GitHub Actions | None on purpose |

Check: `gh api repos/Technophyle-0926/job-hunter/rulesets` and Settings → General on github.com.
**After moving the repo between accounts, re-check the rulesets' bypass list:** a transfer empties it,
which would block even you from pushing to `main`.

Forking can't be switched off for public repositories. A fork gives no rights beyond the LICENSE.
Don't add collaborators: on a personal account they would get write access (the rules still stop them
changing `main`, but they could create other branches).

## Working on it

```bash
python scripts/check.py      # before every push
git push
```

The pre-commit hook (`python scripts/check.py --install-hook`) blocks personal data and missing copyright
headers. Install it again on every new computer.

## Releasing

1. Add a `## X.Y.Z` section to `CHANGELOG.md` and set `__version__` in `jobhunter/__init__.py`
   (PEP 440, e.g. `2.0.0b2` for a beta, `2.0.0` for a release).
2. Commit, then tag and push:
   ```bash
   git tag -a v2.0.0 -m "v2.0.0" && git push && git push origin v2.0.0
   ```
3. `python scripts/release.py v2.0.0` (add `--prerelease` for a beta, `--dry-run` to only build).

Users get the new version with `jh update` or by running the installer again.

## Finding copies of the code

Every copy contains the build mark `BUILD_MARK` from `jobhunter/__init__.py`. Search for it:

- GitHub: `https://github.com/search?q=<BUILD_MARK>&type=code`
- Forks: `gh api repos/Technophyle-0926/job-hunter/forks --jq '.[].full_name'`
- Also search the web for "Job Hunter" "Meet Vishavadia".

If someone republishes, sells or rebrands it, report it with GitHub's DMCA form:
https://github.com/contact/dmca (other sites have similar forms). Keep screenshots and links.

## Moving to another computer

On the old computer: `jh data export` (choose a password). On the new one: install, then
`jh data import FILE`, then `python scripts/check.py --install-hook`. Your `HANDOFF.md` and
`.private-words` travel inside the file. Log in to job sites again; saved logins don't move.

## Undoing a bad push

Only you can push. If you pushed something by mistake, fix it in a new commit and push again. If it was
personal data or a key, treat it as public: change the key/password at once, then
remove it from history (ask an AI assistant for `git filter-repo` steps, back up first) and force-push
with the ruleset bypass.
