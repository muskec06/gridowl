# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Writes the monthly per-meter workbooks described in docs/integrations/meter-excel.md."""

from calendar import month_name, monthrange
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import Workbook

from gridowl.core.time import day_hours, day_start
from sim.demo.consumption import METERS, arrived

MONTHS = [month_name[i] for i in range(1, 13)]
HEADERS = {
    "en": ["Time", "Date", "Consumption", "Generation"],
    "tr": ["Saat", "Tarih", "Tüketim", "Üretim"],
}


def file_name(meter_id: str, year: int, month: int) -> str:
    return f"OSF_{MONTHS[month - 1]}_{year}_{meter_id}.xlsx"


def write_month(
    folder: Path, meter_id: str, year: int, month: int, now: datetime, language: str = "en"
) -> Path:
    """One workbook as the portal shows it at `now`: hours not yet read are 0."""
    first = date(year, month, 1)
    last = date(year, month, monthrange(year, month)[1])
    known = arrived(meter_id, day_start(first), day_start(last + timedelta(days=1)), now)
    values = {stamp.to_pydatetime(): kwh for stamp, kwh in known["consumption_kwh"].items()}  # type: ignore[union-attr]
    book = Workbook(write_only=True)
    sheet = book.create_sheet("OSF")
    sheet.append(HEADERS[language])
    for number in range(1, last.day + 1):
        for hour, start in enumerate(day_hours(date(year, month, number))):
            label = f"{hour:02d}-{(hour + 1) % 24:02d}"
            sheet.append([label, number, float(values.get(start, 0.0)), 0.0])
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / file_name(meter_id, year, month)
    book.save(path)
    return path


def write_months(folder: Path, now: datetime, months: int) -> list[Path]:
    """The current month and the ones before it, for every demo meter."""
    local_now = now.astimezone(day_start(now.date()).tzinfo)
    paths: list[Path] = []
    for back in range(months):
        serial = local_now.year * 12 + local_now.month - 1 - back
        for meter in METERS:
            paths.append(write_month(folder, meter.meter_id, serial // 12, serial % 12 + 1, now))
    return paths
