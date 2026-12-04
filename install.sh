#!/usr/bin/env bash
# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
# Install or update Job Hunter on macOS / Linux:
#   curl -fsSL https://raw.githubusercontent.com/Technophyle-0926/job-hunter/main/install.sh | bash
# Installs into ~/JobHunter (set JH_DIR to choose another folder). Your profiles are never touched.
set -euo pipefail
REPO="${JH_REPO:-https://github.com/Technophyle-0926/job-hunter.git}"
DIR="${JH_DIR:-$HOME/JobHunter}"

echo "Job Hunter installer · © 2026 Meet Vishavadia · personal use only (see LICENSE)"
if ! command -v git >/dev/null 2>&1; then
  if [ "$(uname)" = "Darwin" ]; then
    echo "git is needed. Run:  xcode-select --install   (Apple's free developer tools), then run this again."
  else
    echo "git is needed. Install it with your package manager (e.g. sudo apt install git), then run this again."
  fi
  exit 1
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
if [ -t 0 ]; then bash setup.sh
elif (exec </dev/tty) 2>/dev/null; then bash setup.sh </dev/tty
else bash setup.sh </dev/null
fi
