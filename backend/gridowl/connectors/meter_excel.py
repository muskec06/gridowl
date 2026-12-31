# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Reads the monthly per-meter workbooks described in docs/integrations/meter-excel.md."""

import io
import re
import zipfile
from calendar import monthrange
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Protocol

from openpyxl import load_workbook

from gridowl.core.time import day_hours

MAX_UNPACKED_BYTES = 50_000_000

_MONTHS = [
    ("january", "ocak"),
    ("february", "subat"),
    ("march", "mart"),
    ("april", "nisan"),
    ("may", "mayis"),
    ("june", "haziran"),
    ("july", "temmuz"),
    ("august", "agustos"),
    ("september", "eylul"),
    ("october", "ekim"),
    ("november", "kasim"),
    ("december", "aralik"),
]
_MONTH_NUMBER = {name: i for i, names in enumerate(_MONTHS, start=1) for name in names}
_HEADERS = {
    "time": "time",
    "saat": "time",
    "date": "date",
    "tarih": "date",
    "consumption": "consumption",
    "tuketim": "consumption",
    "generation": "generation",
    "uretim": "generation",
}
_NAME = re.compile(r"^OSF_([^_]+)_(\d{4})_([^_\s]+?)(?: ?\(\d+\))?\.xlsx$", re.IGNORECASE)
_TO_ASCII = str.maketrans("çğıöşüâ", "cgiosua")


class FileProblem(Exception):
    """The file cannot be imported. `code` is explained by the user interface."""

    def __init__(self, code: str, row: int | None = None):
        super().__init__(code)
        self.code = code
        self.row = row


@dataclass(frozen=True)
class FileName:
    year: int
    month: int
    meter_id: str


@dataclass(frozen=True)
class ExcelHour:
    hour: datetime  # UTC start
    consumption_kwh: float
    generation_kwh: float

    @property
    def is_zero(self) -> bool:
        return self.consumption_kwh == 0 and self.generation_kwh == 0


def plain(text: object) -> str:
    """Lower case without Turkish letters; İ and I both become i."""
    lowered = str(text or "").strip().replace("İ", "i").replace("I", "i").lower()
    return lowered.translate(_TO_ASCII).replace("\u0307", "")


def is_name(file_name: str) -> bool:
    return _NAME.match(file_name.strip()) is not None


def parse_name(file_name: str) -> FileName:
    match = _NAME.match(file_name.strip())
    month = _MONTH_NUMBER.get(plain(match[1])) if match else None
    if match is None or month is None:
        raise FileProblem("file_name")
    return FileName(int(match[2]), month, match[3])


def _sheet_rows(content: bytes) -> Iterator[tuple[Any, ...]]:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            if sum(item.file_size for item in archive.infolist()) > MAX_UNPACKED_BYTES:
                raise FileProblem("file_too_large")
        book = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except FileProblem:
        raise
    except Exception:  # the library raises many kinds of errors for a broken file
        raise FileProblem("not_a_workbook") from None
    try:
        yield from book.worksheets[0].iter_rows(values_only=True)
    finally:
        book.close()


def number_of(value: object, row: int) -> float:
    if value is None or value == "":
        return 0.0
    if isinstance(value, str):
        text = value.strip()
        if "," in text:  # 1.234,5
            text = text.replace(".", "").replace(",", ".")
        try:
            value = float(text)
        except ValueError:
            raise FileProblem("bad_value", row) from None
    if isinstance(value, bool) or not isinstance(value, int | float) or not 0 <= value < 1e9:
        raise FileProblem("bad_value", row)
    return float(value)


def parse(content: bytes, name: FileName) -> list[ExcelHour]:
    """All hours of the file in time order, zeros included."""
    rows = _sheet_rows(content)
    header = next(rows, ())
    columns = {_HEADERS[plain(c)]: i for i, c in enumerate(header) if plain(c) in _HEADERS}
    if not {"time", "date", "consumption"} <= columns.keys():
        raise FileProblem("missing_columns")
    last_day = monthrange(name.year, name.month)[1]
    found: dict[datetime, ExcelHour] = {}
    for number, row in enumerate(rows, start=2):
        if all(cell in (None, "") for cell in row):
            continue

        def cell(column: str, row: tuple[Any, ...] = row) -> Any:
            index = columns.get(column)
            return row[index] if index is not None and index < len(row) else None

        time = re.match(r"^(\d{2})\s*[-:]", str(cell("time") or "").strip())
        try:
            day = int(cell("date"))
        except (TypeError, ValueError):
            raise FileProblem("bad_day", number) from None
        if time is None or int(time[1]) > 23:
            raise FileProblem("bad_time", number)
        if not 1 <= day <= last_day:
            raise FileProblem("bad_day", number)
        hour = day_hours(date(name.year, name.month, day))[int(time[1])]
        if hour in found:
            raise FileProblem("repeated_hour", number)
        found[hour] = ExcelHour(
            hour, number_of(cell("consumption"), number), number_of(cell("generation"), number)
        )
    if not found:
        raise FileProblem("no_rows")
    return [found[hour] for hour in sorted(found)]


class _Hour(Protocol):
    @property
    def hour(self) -> datetime: ...
    @property
    def is_zero(self) -> bool: ...


def arrived[H: _Hour](hours: Sequence[H], others: Sequence[Sequence[H]]) -> list[H]:
    """Hours of a consumption meter that have been read.

    The portal shows 0 for an hour it has not read. So a 0 at the end, or while another meter
    of the same import has a value, means "not arrived yet"; any other 0 is a reading.
    """
    others_read = {h.hour for other in others for h in other if not h.is_zero}
    last = max((i for i, h in enumerate(hours) if not h.is_zero), default=-1)
    return [h for h in hours[: last + 1] if not h.is_zero or h.hour not in others_read]
