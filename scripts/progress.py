# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Progress summary from docs/STATUS.md and git; raw data for reports."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()


status = (ROOT / "docs/STATUS.md").read_text(encoding="utf-8")
for line in status.splitlines():
    if line.startswith("**") or line.startswith("## Phase"):
        print(line.replace("*", ""))
rows = re.findall(r"^\| (\d\d\w? [^|]+) \| docs/steps/[^|]+ \| ([^|]+) \|", status, re.M)
print(f"steps in this phase: {sum(s.startswith('done') for _, s in rows)}/{len(rows)} done")
files = git("ls-files").splitlines()
tests = [f for f in files if re.search(r"(/test_[^/]+\.py|\.(test|spec)\.tsx?)$", f)]
print(f"files: {len(files)} tracked, {len(tests)} test files")
print("last commits:")
print(git("log", "--oneline", "-8"))
