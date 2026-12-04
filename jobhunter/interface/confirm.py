# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Confirmations for destructive actions. Every one of them cancels on Esc, Ctrl+C, an empty
answer or a wrong answer; nothing is ever deleted by default.

  yes_no        low-risk actions (log out, clear history): default No
  type_word     deleting a profile: type its name
  type_code     reset / panic delete: type a random code shown on screen, then a countdown
"""
from __future__ import annotations

import random
import sys
import time

from jobhunter.interface import ui


def yes_no(question: str) -> bool:
    return ui.interactive() and ui.confirm(question, default=False)


def type_word(word: str, what: str) -> bool:
    if not ui.interactive():
        return False
    ui.console.print(f"Type [bold red]{word}[/] to {what}, or press Esc to cancel.")
    ans = ui.text("Confirm")
    if ans is not None and ans.strip() == word:
        return True
    ui.info("Cancelled. Nothing was deleted.")
    return False


def random_code(prefix: str = "DESTROY") -> str:
    return f"{prefix} {random.SystemRandom().randint(1000, 9999)}"


def _key_pressed(timeout: float) -> bool:
    """Waits up to `timeout` seconds; True if any key was pressed."""
    if sys.platform == "win32":
        import msvcrt
        end = time.time() + timeout
        while time.time() < end:
            if msvcrt.kbhit():
                msvcrt.getwch()
                return True
            time.sleep(0.05)
        return False
    import select
    import termios
    import tty
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        r, _, _ = select.select([sys.stdin], [], [], timeout)
        if r:
            sys.stdin.read(1)
            return True
        return False
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def countdown(seconds: int = 5) -> bool:
    """True if the countdown finished, False if the user pressed a key."""
    try:
        for s in range(seconds, 0, -1):
            ui.console.print(f"\r[bold red]Deleting in {s}…[/] press any key to cancel ", end="")
            if _key_pressed(1.0):
                ui.console.print()
                ui.info("Cancelled. Nothing was deleted.")
                return False
        ui.console.print()
        return True
    except KeyboardInterrupt:
        ui.console.print()
        ui.info("Cancelled. Nothing was deleted.")
        return False


def type_code(what: str, seconds: int = 5, prefix: str = "DESTROY") -> bool:
    """The strongest confirmation: a random code (so muscle memory or a script can't do it) plus a countdown."""
    if not ui.interactive():
        ui.err("This only runs in an interactive terminal, so it can't be triggered by a script or schedule.")
        return False
    code = random_code(prefix)
    ui.console.print(f"\nTo {what}, type [bold red]{code}[/] exactly. Esc or anything else cancels.")
    ans = ui.text("Confirmation code")
    if ans is None or ans.strip() != code:
        ui.info("Code didn't match. Cancelled. Nothing was deleted.")
        return False
    return countdown(seconds)
