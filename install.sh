#!/usr/bin/env bash
# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
# Install or update Job Hunter on macOS / Linux. In Terminal:
#   curl -fsSL https://raw.githubusercontent.com/Technophyle-0926/job-hunter/main/install.sh | bash
# Installs into ~/JobHunter (set JH_DIR to choose another folder). Your profiles are never touched.
set -euo pipefail
SLUG="${JH_SLUG:-Technophyle-0926/job-hunter}"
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
if [ -e "$DIR" ] && [ ! -d "$DIR/.git" ]; then
  echo "$DIR already exists and isn't a Job Hunter install. Choose another folder: JH_DIR=/path/to/folder"
  exit 1
fi

get() {   # download or update without asking for a password
  if [ -d "$DIR/.git" ]; then GIT_TERMINAL_PROMPT=0 git -C "$DIR" pull --ff-only --quiet
  else GIT_TERMINAL_PROMPT=0 git clone --quiet "$REPO" "$DIR"; fi
}
if [ -d "$DIR/.git" ]; then echo "Updating $DIR"; else echo "Downloading into $DIR"; fi
if ! get; then
  # Normally no sign-in is needed. If the repository is private again, sign in with the GitHub CLI.
  if [ -z "${JH_REPO:-}" ] && command -v gh >/dev/null 2>&1; then
    echo "Signing in to GitHub…"
    gh auth status >/dev/null 2>&1 || gh auth login --hostname github.com --git-protocol https --web <"$TTY"
    gh auth setup-git --hostname github.com
    get || { echo "Couldn't download $SLUG. Check your access and internet connection."; exit 1; }
  else
    echo "Couldn't download $SLUG. Check your internet connection and try again."
    exit 1
  fi
fi
cd "$DIR"
# setup.sh asks questions: read the answers from the keyboard even when this script came through a pipe
if [ -t 0 ]; then bash setup.sh; else bash setup.sh <"$TTY"; fi
