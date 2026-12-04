# Maintainer guide

Only the owner needs this page.

## Where it lives

`github.com/meet-vishavadia/job-hunter`: a **private** repository in the free organization
`meet-vishavadia`, which you own. It was moved there from your personal account on 2026-12-04 (old links
redirect).

| Setting | Value |
|---|---|
| Visibility | Private: only you and the people you invite can see it |
| Organization default permission | No permission (members see nothing unless added to the repo) |
| Forking of private repositories | Off (organization setting) |
| People | Invited as **outside collaborators** with the **Read** role: clone, pull updates, open issues. They can't push, merge, or change settings. |
| Issues | On, with the bug and idea forms (blank issues off) |
| Wiki, Projects, Discussions | Off |
| GitHub Actions | None on purpose |
| Dependabot alerts | On |

Rulesets aren't enforced on private repositories on the free plan, and they aren't needed: Read
collaborators can't push anything, so only you can change `main`.

## Inviting and removing people

```bash
# invite (they get an email; Read = use only)
gh api -X PUT repos/meet-vishavadia/job-hunter/collaborators/THEIR_GITHUB_NAME -f permission=pull
# who has access, and pending invitations
gh api repos/meet-vishavadia/job-hunter/collaborators --jq '.[] | "\(.login): \(.role_name)"'
gh api repos/meet-vishavadia/job-hunter/invitations --jq '.[] | "\(.invitee.login) (pending)"'
# remove someone
gh api -X DELETE repos/meet-vishavadia/job-hunter/collaborators/THEIR_GITHUB_NAME
```

Or on github.com: the repo → Settings → Collaborators and teams → Add people → role **Read**.

Your friend then: accepts the email invitation (or opens
`https://github.com/meet-vishavadia/job-hunter/invitations` while signed in; invitations expire after
7 days), and installs with one of the three ways in the README (GitHub CLI, plain git, or GitHub Desktop).
Never give anyone Write, Maintain or Admin. Removing someone stops their access and updates; a copy they
already downloaded keeps working on their computer, but the LICENSE ends their right to use it.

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

The repository was public for a short time on 2026-12-04. Every copy contains the build mark `BUILD_MARK` from `jobhunter/__init__.py`. Search for it:

- GitHub: `https://github.com/search?q=<BUILD_MARK>&type=code`
- Also search the web for "Job Hunter" "Meet Vishavadia".

If someone republishes, sells or rebrands it, report it with GitHub's DMCA form:
https://github.com/contact/dmca (other sites have similar forms). Keep screenshots and links.

## Moving to another computer

On the old computer: `jh data export` (choose a password). On the new one: install, then
`jh data import FILE`, then `python scripts/check.py --install-hook`. Your `HANDOFF.md` and
`.private-words` travel inside the file. Log in to job sites again; saved logins don't move.

## Undoing a bad push

Only you can push. If you pushed something by mistake, fix it in a new commit and push again. If it was
personal data or a key, treat it as seen by everyone you invited: change the key/password at once, then
remove it from history (ask an AI assistant for `git filter-repo` steps, back up first) and force-push.
