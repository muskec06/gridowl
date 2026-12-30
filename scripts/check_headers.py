# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Every tracked or new source file starts with the SPDX and copyright header."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUFFIXES = {".py", ".sh", ".ts", ".tsx", ".css", ".js", ".mjs"}

listed = subprocess.run(
    ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
    cwd=ROOT,
    capture_output=True,
    text=True,
    check=True,
).stdout.splitlines()
bad: list[str] = []
count = 0
for name in listed:
    path = ROOT / name
    if path.suffix not in SUFFIXES or not path.exists():
        continue
    count += 1
    head = "\n".join(path.read_text(encoding="utf-8").splitlines()[:4])
    if "LicenseRef-gridowl-Proprietary" not in head or "Copyright (C)" not in head:
        bad.append(name)
for name in bad:
    print(f"{name}: missing header")
print(f"headers: {'FAIL' if bad else 'ok'}, {count} files")
sys.exit(1 if bad else 0)
