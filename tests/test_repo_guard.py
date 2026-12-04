# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Every tracked file must pass the personal-data guard (scripts/guard.py)."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("guard", Path(__file__).resolve().parents[1] / "scripts" / "guard.py")
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


def test_no_personal_data_tracked():
    problems = guard.scan()
    assert not problems, "\n".join(problems)


def test_guard_catches_leaks():
    for leak in ("a.b" + "@" + "gmail.com", "+91 98765 " + "43210", "expected_ctc_lpa: 7", "AIza" + "x" * 35):
        assert guard.check_text("README.md", leak, []), leak
    assert not guard.check_text("README.md", "x@example.com +91 90000 00000", [])
    assert guard.FORBIDDEN_PATHS.search("profiles/meet/resume.json")
    assert not guard.FORBIDDEN_PATHS.search("tests/fixtures/profiles/sam/resume.json")


def test_copyright_headers():
    import subprocess
    import sys
    root = Path(__file__).resolve().parents[1]
    r = subprocess.run([sys.executable, "scripts/headers.py"], cwd=root, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
