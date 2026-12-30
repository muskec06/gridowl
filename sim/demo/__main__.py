# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Write the demo files: python -m sim.demo <folder> [months]."""

import sys
from pathlib import Path

from gridowl.core.time import utc_now
from sim.demo.excel import write_months

folder = Path(sys.argv[1])
months = int(sys.argv[2]) if len(sys.argv) > 2 else 3
paths = write_months(folder, utc_now(), months)
print(f"demo files: {len(paths)} workbooks in {folder}")
