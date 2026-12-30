# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Files for the entry screens of the balancing market system (TPYS), uploaded by a person.

The layout is ASSUMED: no template of the screen has been seen yet. It is written down here and
nowhere else, so a real template changes one function (docs/integrations/tpys-dgp.md)."""

import csv
import io
from collections.abc import Sequence
from datetime import date
from decimal import Decimal


def schedule(day: date, unit_code: str, megawatts: Sequence[Decimal]) -> bytes:
    """KGÜP: one row per hour in MW, the mean power of the hour. Production is positive,
    consumption negative. Semicolons, decimal comma and the byte order mark are what a Turkish
    Excel writes."""
    text = io.StringIO()
    rows = csv.writer(text, delimiter=";", lineterminator="\r\n")
    rows.writerow(["Tarih", "Saat", "UEVÇB EIC", "KGÜP (MW)"])
    for hour, value in enumerate(megawatts):
        period = f"{hour:02d}:00-{hour + 1:02d}:00"
        rows.writerow([f"{day:%d.%m.%Y}", period, unit_code, f"{value:.1f}".replace(".", ",")])
    return text.getvalue().encode("utf-8-sig")
