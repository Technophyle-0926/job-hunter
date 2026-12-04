# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Terminal interface helpers: arrow-key menus (questionary) and tidy output (rich).

Keys everywhere:  ↑/↓ move · Enter select · Space tick (in lists) · Esc back · Ctrl+C quit
"""
from __future__ import annotations

import os
import sys

import questionary
from rich.console import Console
from rich.panel import Panel
from rich.markup import escape
from rich.table import Table
from rich.text import Text

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

console = Console(highlight=False)
Choice = questionary.Choice        # re-exported so menus only import ui
Separator = questionary.Separator
BACK = "__back__"
ACCENT = "#2457a6"

STYLE = questionary.Style([
    ("qmark", f"fg:{ACCENT} bold"), ("question", "bold"), ("pointer", f"fg:{ACCENT} bold"),
    ("highlighted", f"fg:{ACCENT} bold"), ("selected", "fg:#2e7d32"), ("answer", f"fg:{ACCENT} bold"),
    ("instruction", "fg:#888888 italic"), ("separator", "fg:#888888"), ("disabled", "fg:#888888 italic"),
])

# Old Windows consoles (cmd.exe before Windows Terminal) can't draw emoji: use plain symbols there.
FANCY = not getattr(console, "legacy_windows", False) and os.environ.get("JH_PLAIN") != "1"


def icon(emoji: str, plain: str = "") -> str:
    return emoji if FANCY else plain


def interactive() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def _escape_returns(q, value):
    """Make Esc answer the prompt with `value` (questionary has no Esc binding of its own)."""
    from prompt_toolkit.key_binding import KeyBindings, merge_key_bindings

    kb = KeyBindings()

    @kb.add("escape", eager=True)
    def _(event):
        event.app.exit(result=value)

    app = q.application
    app.key_bindings = merge_key_bindings([app.key_bindings, kb]) if app.key_bindings else kb
    return q


def select(message: str, choices: list, default=None, hint: str = "↑↓ move · Enter select · Esc back"):
    """Arrow-key single choice. Returns the chosen value, or BACK on Esc / Ctrl+C."""
    q = questionary.select(message, choices=choices, default=default, style=STYLE, qmark="›",
                           instruction=f"({hint})", use_indicator=False)
    r = _escape_returns(q, BACK).ask(kbi_msg="")
    return BACK if r is None else r


def checkbox(message: str, choices: list, hint: str = "Space tick · a all · i invert · Enter confirm · Esc back"):
    """Space to tick several. Returns the list of ticked values, or None on Esc / Ctrl+C."""
    q = questionary.checkbox(message, choices=choices, style=STYLE, qmark="›", instruction=f"({hint})")
    r = _escape_returns(q, BACK).ask(kbi_msg="")
    return None if r in (None, BACK) else r


def confirm(message: str, default: bool = False) -> bool:
    q = questionary.confirm(message, default=default, style=STYLE, qmark="›")
    r = _escape_returns(q, default).ask(kbi_msg="")
    return default if r is None else bool(r)


def text(message: str, default: str = "", validate=None, multiline: bool = False) -> str | None:
    """Text input. Returns None on Esc / Ctrl+C (= keep the old value)."""
    kw = {"validate": validate} if validate else {}
    q = questionary.text(message, default=str(default or ""), style=STYLE, qmark="›", multiline=multiline, **kw)
    r = _escape_returns(q, None).ask(kbi_msg="")
    return r


def password(message: str) -> str | None:
    """Hidden input. Returns None on Esc / Ctrl+C."""
    q = questionary.password(message, style=STYLE, qmark="›")
    return _escape_returns(q, None).ask(kbi_msg="")


def path(message: str, default: str = "") -> str | None:
    q = questionary.path(message, default=default, style=STYLE, qmark="›")
    r = _escape_returns(q, None).ask(kbi_msg="")
    return clean_path(r) if r else None


def clean_path(p: str) -> str:
    """Accepts paths dragged into the terminal: quoted ('…' / "…") or with backslash-escaped spaces."""
    p = p.strip()
    if len(p) >= 2 and p[0] == p[-1] and p[0] in "'\"":
        p = p[1:-1]
    elif os.name != "nt":
        p = p.replace("\\ ", " ")
    return os.path.expanduser(p)


def pause(message: str = "Press any key to continue…") -> None:
    if interactive():
        questionary.press_any_key_to_continue(message, style=STYLE).ask()


# ------------------------------------------------------------------ output
def ok(msg: str) -> None:
    console.print(f"[green]{icon('✔', '+')}[/] {msg}")


def info(msg: str) -> None:
    console.print(f"[{ACCENT}]{icon('›', '>')}[/] {msg}")


def warn(msg: str) -> None:
    console.print(f"[yellow]{icon('⚠', '!')}[/] {msg}")


def err(msg: str) -> None:
    console.print(f"[red]{icon('✘', 'x')}[/] {msg}")


def title(msg: str, sub: str = "") -> None:
    console.print()
    console.print(Panel(Text.from_markup(f"[bold]{msg}[/]" + (f"\n[dim]{sub}[/]" if sub else "")),
                        border_style=ACCENT, expand=False, padding=(0, 2)))


def score_bar(score: int | None, width: int = 10) -> Text:
    if score is None:
        return Text("—", style="dim")
    s = max(0, min(100, int(score)))
    filled = round(s / 100 * width)
    color = "green" if s >= 70 else "yellow" if s >= 50 else "red"
    block, empty = (icon("█", "#"), icon("░", "."))
    return Text.assemble((block * filled, color), (empty * (width - filled), "dim"), f" {s:>3}")


def link(url: str, label: str | None = None, width: int = 90) -> str:
    """Clickable link (in terminals that support it). Long URLs are shown shortened."""
    if not url:
        return ""
    if label is None:
        label = url if len(url) <= width else url[:width - 1] + "…"
    return f"[link={url}]{escape(label)}[/link]"


def table(*columns, **kw) -> Table:
    t = Table(header_style=f"bold {ACCENT}", border_style="dim", show_lines=False, **kw)
    for c in columns:
        if isinstance(c, tuple):
            t.add_column(c[0], **c[1])
        else:
            t.add_column(c)
    return t
