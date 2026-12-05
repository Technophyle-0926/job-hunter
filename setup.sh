#!/usr/bin/env bash
# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
# One-time setup on macOS / Linux:  bash setup.sh
set -euo pipefail
cd "$(dirname "$0")"
PY=""
new_enough() { "$1" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1; }
for c in python3.14 python3.13 python3.12 python3.11 python3; do
  if command -v "$c" >/dev/null 2>&1 && new_enough "$c"; then PY="$c"; break; fi
done
if [ -z "$PY" ]; then
  echo "Python 3.11 or newer is needed (3.12 recommended). Install it from https://www.python.org/downloads/"
  echo "(Mac with Homebrew: brew install python@3.12) and run this again."; exit 1
fi
echo "Using $($PY --version)"
# A .venv made by an older or missing Python (e.g. an earlier failed setup) is rebuilt.
if [ -d .venv ] && ! new_enough .venv/bin/python; then
  echo "Rebuilding the .venv folder (it was made with an older Python)."
  rm -rf .venv
fi
[ -d .venv ] || "$PY" -m venv .venv
fail() { echo; echo "Setup stopped: $1"; exit 1; }
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -c constraints.txt -e ".[dev]" \
  || fail "installing the Python packages failed (see the messages above). Check your internet connection and run this again."
.venv/bin/python -m playwright install chromium \
  || fail "downloading the browser (Chromium) failed. Check your internet connection and run this again."
mkdir -p profiles logs

BIN="$HOME/.local/bin"
if ! command -v jh >/dev/null 2>&1; then
  echo
  read -r -p "Add a 'jh' command to $BIN so you can run it from any folder? [y/N] " yn || yn=n
  if [[ "$yn" =~ ^[Yy] ]]; then
    mkdir -p "$BIN"
    ln -sf "$PWD/.venv/bin/jh" "$BIN/jh"
    case ":$PATH:" in *":$BIN:"*) ;; *) echo "Add this line to your ~/.zshrc or ~/.bashrc:  export PATH=\"\$HOME/.local/bin:\$PATH\"";; esac
  fi
fi
echo
.venv/bin/jh doctor || true
echo
echo "Done. Start with:  jh      (or .venv/bin/jh)"
