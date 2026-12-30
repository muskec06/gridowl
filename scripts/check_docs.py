# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Docs check: step files named in STATUS exist; relative links in docs resolve."""

import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
bad: list[str] = []
status = (root / "docs/STATUS.md").read_text(encoding="utf-8")
for path in re.findall(r"docs/steps/[\w\-/]+\.md", status):
    if not (root / path).exists():
        bad.append(f"STATUS names a missing step file: {path}")
for md in [root / "README.md", root / "CLAUDE.md", *sorted((root / "docs").rglob("*.md"))]:
    for target in re.findall(
        r"\]\((?!https?://|#|mailto:)([^)#]+)", md.read_text(encoding="utf-8")
    ):
        if not (md.parent / target).exists():
            bad.append(f"{md.relative_to(root)}: broken link {target}")
for line in bad:
    print(line)
print(f"docs: {'FAIL' if bad else 'ok'}")
sys.exit(1 if bad else 0)
