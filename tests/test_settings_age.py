# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Settings → "Only jobs / gigs posted within" (search.hours_old, freelance.hours_old)."""
import pytest

from jobhunter.core import config
from jobhunter.interface import ui
from jobhunter.interface.menus import settings


@pytest.mark.parametrize("hours, label", [
    (24, "Last 24 hours"), (72, "Last 3 days"), (168, "Last 7 days"), (720, "Last 30 days"),
    (12, "Last 12 hours"), (1, "Last 1 hour"), (48, "Last 2 days"), (50, "Last 50 hours"),
    (0, "Any time (no limit)"), (None, "Any time (no limit)")])
def test_age_label(hours, label):
    assert settings.age_label(hours) == label


@pytest.mark.parametrize("text, hours", [
    ("5", 120), (" 5 ", 120), ("5d", 120), ("12h", 12), ("12H", 12), ("12 h", 12), ("1h", 1),
    ("90", 2160), ("2160h", 2160)])
def test_parse_age_valid(text, hours):
    assert settings.parse_age(text) == hours


@pytest.mark.parametrize("text", ["", None, "0", "0h", "-3", "abc", "91", "2161h", "1.5", "h", "5x"])
def test_parse_age_invalid(text):
    assert settings.parse_age(text) is None


def _script(monkeypatch, select, texts=()):
    texts = list(texts)
    errors, warnings = [], []
    monkeypatch.setattr(ui, "select", lambda *a, **k: select)
    monkeypatch.setattr(ui, "text", lambda *a, **k: texts.pop(0) if texts else None)
    monkeypatch.setattr(ui, "err", errors.append)
    monkeypatch.setattr(ui, "warn", warnings.append)
    return errors, warnings


def test_choose_preset(monkeypatch):
    _script(monkeypatch, 168)
    assert settings.choose_age("Only jobs posted within", 72) == 168


def test_choose_back(monkeypatch):
    _script(monkeypatch, ui.BACK)
    assert settings.choose_age("Only jobs posted within", 72) is None


def test_choose_custom_retries_after_bad_input(monkeypatch):
    errors, warnings = _script(monkeypatch, "custom", ["abc", "12h"])
    assert settings.choose_age("Only jobs posted within", 72) == 12
    assert errors == [settings.AGE_HELP] and not warnings


def test_choose_custom_empty_cancels(monkeypatch):
    _script(monkeypatch, "custom", [""])
    assert settings.choose_age("Only jobs posted within", 72) is None


def test_choose_custom_long_range_warns(monkeypatch):
    _, warnings = _script(monkeypatch, "custom", ["45"])
    assert settings.choose_age("Only jobs posted within", 72) == 45 * 24
    assert len(warnings) == 1


def test_saved_value_reaches_config(add_profile):
    prof = add_profile()
    config.save_profile_values(prof, settings._nest("search.hours_old", 120))
    config.save_profile_values(prof, settings._nest("freelance.hours_old", 12))
    cfg = config.load(prof)
    assert cfg["search"]["hours_old"] == 120
    assert cfg["freelance"]["hours_old"] == 12
