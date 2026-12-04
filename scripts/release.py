# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Make a GitHub release from your computer (no GitHub Actions).

  python scripts/release.py v2.0.0-beta.1 --prerelease [--dry-run]

Steps: checks pass → tag exists and is pushed → zip of the tagged code + SHA256SUMS in dist/ →
`gh release create` with the notes for that version from CHANGELOG.md. --dry-run stops before uploading.
"""
from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"


def run(*cmd: str, capture: bool = True) -> str:
    r = subprocess.run(cmd, cwd=ROOT, capture_output=capture, text=True)
    if r.returncode != 0:
        sys.exit(f"Failed: {' '.join(cmd)}\n{(r.stderr or r.stdout or '').strip()}")
    return (r.stdout or "").strip()


def notes_for(version: str) -> str:
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    m = re.search(rf"^## {re.escape(version)}\b.*?$(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not m:
        sys.exit(f"CHANGELOG.md has no section '## {version}'.")
    return m.group(1).strip()


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args or not args[0].startswith("v"):
        sys.exit(__doc__)
    tag, version = args[0], args[0][1:]
    pre, dry = "--prerelease" in sys.argv, "--dry-run" in sys.argv
    if run("git", "status", "--porcelain", "--untracked-files=no"):
        sys.exit("Commit or undo your changes first.")
    run(sys.executable, "scripts/check.py", "--fast", capture=False)
    if not run("git", "tag", "--list", tag):
        sys.exit(f"Tag {tag} doesn't exist. Create it:  git tag -a {tag} -m '{tag}'  then push it.")
    if not dry and tag not in run("git", "ls-remote", "--tags", "origin", tag):
        sys.exit(f"Push the tag first:  git push origin {tag}")
    notes = notes_for(version)
    DIST.mkdir(exist_ok=True)
    name = f"JobHunter-{version}"
    zip_path = DIST / f"{name}.zip"
    run("git", "archive", "--format=zip", f"--prefix={name}/", "-o", str(zip_path), tag)
    sums = DIST / "SHA256SUMS"
    sums.write_text(f"{hashlib.sha256(zip_path.read_bytes()).hexdigest()}  {zip_path.name}\n", encoding="utf-8")
    notes_file = DIST / "notes.md"
    notes_file.write_text(notes + "\n\nInstall: see the README. Verify the download with SHA256SUMS.\n"
                          "\nJob Hunter © 2026 Meet Vishavadia. Personal use only; see LICENSE.\n", encoding="utf-8")
    print(f"Built {zip_path.name} and SHA256SUMS in dist/")
    if dry:
        print("Dry run: nothing uploaded.")
        return
    cmd = ["gh", "release", "create", tag, str(zip_path), str(sums), "--title", f"Job Hunter {version}",
           "--notes-file", str(notes_file), "--verify-tag"] + (["--prerelease"] if pre else ["--latest"])
    print(run(*cmd))


if __name__ == "__main__":
    main()
