# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""The layer rule from ARCHITECTURE.md: core ← features ← services ← interface (arrows = 'may be imported by')."""
import re
from pathlib import Path

PKG = Path(__file__).resolve().parents[1] / "jobhunter"
ORDER = ["core", "features", "services", "interface"]
# Known exceptions, documented in ARCHITECTURE.md ("Legacy exceptions"). Don't add to this list.
LEGACY = {("features/jobs.py", "interface"), ("features/gigs.py", "interface"), ("features/ai.py", "interface")}


def test_layers_only_import_downwards():
    bad = []
    for f in PKG.rglob("*.py"):
        rel = f.relative_to(PKG).as_posix()
        layer = rel.split("/")[0]
        if layer not in ORDER:
            continue
        for target in set(re.findall(r"jobhunter\.(core|features|services|interface)\b", f.read_text(encoding="utf-8"))):
            if ORDER.index(target) > ORDER.index(layer) and (rel, target) not in LEGACY:
                bad.append(f"{rel} imports {target}")
    assert not bad, "Layer rule broken (see ARCHITECTURE.md):\n" + "\n".join(sorted(bad))
