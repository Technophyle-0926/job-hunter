#!/usr/bin/env bash
# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
# Install or update Job Hunter on macOS / Linux (invited users only). In Terminal:
#   gh auth login      (once: sign in to GitHub with the account that was invited)
#   gh api repos/meet-vishavadia/job-hunter/contents/install.sh -H "Accept: application/vnd.github.raw" | bash
# Installs into ~/JobHunter (set JH_DIR to choose another folder). Your profiles are never touched.
set -euo pipefail
SLUG="${JH_SLUG:-meet-vishavadia/job-hunter}"
REPO="${JH_REPO:-https://github.com/$SLUG.git}"
DIR="${JH_DIR:-$HOME/JobHunter}"
TTY=/dev/null; (exec </dev/tty) 2>/dev/null && TTY=/dev/tty

echo "Job Hunter installer · © 2026 Meet Vishavadia · personal use only (see LICENSE)"
if ! command -v git >/dev/null 2>&1; then
  if [ "$(uname)" = "Darwin" ]; then
    echo "git is needed. Run:  xcode-select --install   (Apple's free developer tools), then run this again."
  else
    echo "git is needed. Install it with your package manager (e.g. sudo apt install git), then run this again."
  fi
  exit 1
fi
if [ -z "${JH_REPO:-}" ]; then   # the private repo needs a GitHub login (JH_REPO is for local testing)
  if ! command -v gh >/dev/null 2>&1; then
    echo "The GitHub CLI (gh) is needed: https://cli.github.com  (Mac with Homebrew: brew install gh). Then run this again."
    exit 1
  fi
  gh auth status >/dev/null 2>&1 || gh auth login --hostname github.com --git-protocol https --web <"$TTY"
  gh auth setup-git --hostname github.com   # lets git (and `jh update`) use your GitHub login
  if ! gh repo view "$SLUG" >/dev/null 2>&1; then
    echo "Your GitHub account can't see $SLUG. Accept the invitation email first (or ask the author for one)."
    exit 1
  fi
fi
if [ -d "$DIR/.git" ]; then
  echo "Updating $DIR"
  git -C "$DIR" pull --ff-only --quiet
elif [ -e "$DIR" ]; then
  echo "$DIR already exists and isn't a Job Hunter install. Choose another folder: JH_DIR=/path/to/folder"
  exit 1
else
  echo "Downloading into $DIR"
  git clone --quiet "$REPO" "$DIR"
fi
cd "$DIR"
# setup.sh asks questions: read the answers from the keyboard even when this script came through a pipe
if [ -t 0 ]; then bash setup.sh; else bash setup.sh <"$TTY"; fi
