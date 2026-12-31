# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Reads workbooks whose layout a person described; docs/integrations/meter-excel.md."""

import io
import re
import zipfile
from collections import defaultdict
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum
from typing import Any, Literal, Self

from openpyxl import load_workbook
from pydantic import BaseModel, Field, model_validator

from gridowl.connectors.meter_excel import MAX_UNPACKED_BYTES, FileProblem, number_of, plain
from gridowl.core.time import MARKET_TZ

Row = tuple[Any, ...]
MAX_ROWS = 200_000
SHOWN_ROWS, SHOWN_COLUMNS = 15, 40
HOUR = timedelta(hours=1)


class Clock(StrEnum):
    """What the time of a row is. A range such as 00:00-01:00 says it itself."""

    START = "start"
    END = "end"
    NUMBER = "number"  # 1 is the first period of the day


class MeterFrom(StrEnum):
    COLUMN = "column"
    FILE_NAME = "file_name"
    CHOICE = "choice"  # a person says it at each import


class Column(BaseModel):
    index: int = Field(ge=0, lt=1000)
    name: str = Field(min_length=1, max_length=200)  # the heading, by which files are recognized


class Layout(BaseModel):
    sheet: str | None = Field(default=None, max_length=100)  # None: the first
    header_row: int = Field(ge=1, le=SHOWN_ROWS)
    date: Column | None = None  # None: the day stands in the time column
    time: Column
    consumption: Column | None = None
    generation: Column | None = None
    meter: Column | None = None
    meter_from: MeterFrom
    unit: Literal["kWh", "MWh"]
    minutes: Literal[15, 60]
    clock: Clock
    zero_missing: bool = False  # the portal writes 0 for an hour it has not read

    @model_validator(mode="after")
    def _whole(self) -> Self:
        if self.consumption is None and self.generation is None:
            raise ValueError("a column with energy is needed")
        if self.meter_from is MeterFrom.COLUMN and self.meter is None:
            raise ValueError("the column of the meter is needed")
        if self.clock is Clock.NUMBER and self.date is None:
            raise ValueError("numbered periods need a column with the day")
        return self

    @property
    def columns(self) -> list[Column]:
        meter = self.meter if self.meter_from is MeterFrom.COLUMN else None
        found = (self.date, self.time, self.consumption, self.generation, meter)
        return [column for column in found if column]


@dataclass(frozen=True)
class Draft:
    """What the program takes a workbook for; a person corrects it. Columns by index."""

    sheet: str | None = None
    header_row: int = 1
    date: int | None = None
    time: int | None = None
    consumption: int | None = None
    generation: int | None = None
    meter: int | None = None
    meter_from: MeterFrom = MeterFrom.CHOICE
    unit: str = "kWh"
    minutes: int = 60
    clock: Clock = Clock.START


@dataclass(frozen=True)
class Hour:
    hour: datetime  # UTC start
    consumption: float | None  # kWh; None: the file does not have the direction
    generation: float | None

    @property
    def is_zero(self) -> bool:
        return not self.consumption and not self.generation


@dataclass(frozen=True)
class MeterHours:
    meter: str | None  # as the file writes it; None: the file does not say
    hours: list[Hour]  # whole ones, in time order
    incomplete: int  # hours without some of their values


Book = dict[str, list[Row]]


def open_book(content: bytes) -> Book:
    """The rows of every sheet."""
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            if sum(item.file_size for item in archive.infolist()) > MAX_UNPACKED_BYTES:
                raise FileProblem("file_too_large")
        book = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        try:
            found: Book = {}
            for sheet in book.worksheets:
                sheet.reset_dimensions()  # some programs write a wrong size
                rows = [tuple(row) for row in sheet.iter_rows(values_only=True, max_row=MAX_ROWS)]
                found[sheet.title] = rows
            return found
        finally:
            book.close()
    except FileProblem:
        raise
    except Exception:  # the library raises many kinds of errors for a broken file
        raise FileProblem("not_a_workbook") from None


def _cell(row: Row, index: int | None) -> Any:
    value = row[index] if index is not None and index < len(row) else None
    return value.strip() if isinstance(value, str) else value


def _blank(value: Any) -> bool:
    return value is None or value == ""


def _rows_of(book: Book, layout: Layout) -> list[Row] | None:
    if layout.sheet is None:
        return next(iter(book.values()), None)
    return book.get(layout.sheet)


def _places(book: Book, layout: Layout) -> dict[str, int] | None:
    """Heading → where it stands in this file; None when the file has another layout."""
    rows = _rows_of(book, layout)
    if rows is None or len(rows) < layout.header_row:
        return None
    header = [plain(cell) for cell in rows[layout.header_row - 1]]
    found: dict[str, int] = {}
    for column in layout.columns:
        name = plain(column.name)
        if column.index < len(header) and header[column.index] == name:
            place = column.index
        elif header.count(name) == 1:
            place = header.index(name)  # the portal moved it
        else:
            return None
        found[f"{column.index}"] = place
    return found


def fits(book: Book, layout: Layout) -> bool:
    return _places(book, layout) is not None


# --- time ---------------------------------------------------------------------

_DAY_FIRST = re.compile(r"^(\d{1,2})[./-](\d{1,2})[./-](\d{4})")
_YEAR_FIRST = re.compile(r"^(\d{4})[./-](\d{1,2})[./-](\d{1,2})")
_TIMES = re.compile(r"^(\d{1,2})(?:[:.](\d{2}))?(?::\d{2}(?:\.\d+)?)?(\s*[-–]\s*\d{1,2}.*)?$")


def _day(value: object) -> tuple[date, str] | None:
    """The day, and what a text says after it."""
    if isinstance(value, datetime):
        return value.date(), ""
    if isinstance(value, date):
        return value, ""
    if not isinstance(value, str):
        return None
    if match := _DAY_FIRST.match(value):
        parts = int(match[3]), int(match[2]), int(match[1])
    elif match := _YEAR_FIRST.match(value):
        parts = int(match[1]), int(match[2]), int(match[3])
    else:
        return None
    try:
        return date(*parts), value[match.end() :].lstrip(" T")
    except ValueError:
        return None


def _minutes(value: object) -> tuple[int, bool] | None:
    """Minutes since midnight, and whether it was a range, whose beginning is taken."""
    if isinstance(value, datetime | time):
        # a time that Excel calculated may be a fraction of a second early
        return round(value.hour * 60 + value.minute + value.second / 60), False
    if isinstance(value, timedelta):
        return round(value.total_seconds() / 60), False
    if isinstance(value, bool) or _blank(value):
        return None
    if isinstance(value, float) and 0 <= value < 1:  # a part of the day
        return round(value * 1440), False
    match = _TIMES.match(_name_of(value))
    if match is None:
        return None
    minutes = int(match[1]) * 60 + int(match[2] or 0)
    return (minutes, match[3] is not None) if minutes <= 1440 else None


def _start(row: Row, layout: Layout, at: dict[str, int]) -> datetime | str:
    """UTC start of the row's period, or the code of what is wrong."""
    cell = _cell(row, at[str(layout.time.index)])
    if layout.date is None:
        day = _day(cell)
        if day is None:
            return "bad_day"
        when = _minutes(cell if isinstance(cell, datetime) else day[1] or time(0))
    else:
        day = _day(_cell(row, at[str(layout.date.index)]))
        if day is None:
            return "bad_day"
        if layout.clock is Clock.NUMBER:
            whole = isinstance(cell, int | float) or (isinstance(cell, str) and cell.isdigit())
            period = int(cell) if whole else 0
            if not 1 <= period <= 1440 // layout.minutes:
                return "bad_time"
            when = (period - 1) * layout.minutes, True
        else:
            when = _minutes(cell)
    if when is None or when[0] % layout.minutes:
        return "bad_time"
    minutes, known_start = when
    if layout.clock is Clock.END and not known_start:
        minutes -= layout.minutes
    local = datetime.combine(day[0], time(0)) + timedelta(minutes=minutes)
    return local.replace(tzinfo=MARKET_TZ).astimezone(UTC)


# --- reading ------------------------------------------------------------------


def _name_of(value: object) -> str:
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value)


def _is_total(row: Row) -> bool:
    first = next((cell for cell in row if not _blank(cell)), "")
    return isinstance(first, str) and any(w in plain(first) for w in ("toplam", "total"))


def read(book: Book, layout: Layout) -> list[MeterHours]:
    """The hours of each meter of the file. An hour lacking one of its values is only counted:
    the sum of the others is not what was measured."""
    at = _places(book, layout)
    rows = _rows_of(book, layout)
    if at is None or rows is None:
        raise FileProblem("other_layout")

    def place(column: Column | None) -> int | None:
        return at[str(column.index)] if column else None

    use, give = place(layout.consumption), place(layout.generation)
    meter_at = place(layout.meter) if layout.meter_from is MeterFrom.COLUMN else None
    factor = 1000.0 if layout.unit == "MWh" else 1.0
    seen: set[tuple[str | None, datetime]] = set()
    parts: defaultdict[str | None, defaultdict[datetime, list[tuple[float, float]]]]
    parts = defaultdict(lambda: defaultdict(list))
    for number, row in enumerate(rows[layout.header_row :], start=layout.header_row + 1):
        if all(_blank(cell) for cell in row):
            continue
        start = _start(row, layout, at)
        if isinstance(start, str):
            if _is_total(row):
                continue
            raise FileProblem(start, number)
        meter = None
        if meter_at is not None:
            written = _cell(row, meter_at)
            if _blank(written):
                raise FileProblem("no_meter", number)
            meter = _name_of(written)
        if (meter, start) in seen:
            raise FileProblem("repeated_hour", number)
        seen.add((meter, start))
        quarters = parts[meter][start.replace(minute=0)]
        values = _cell(row, use), _cell(row, give)
        if not all(_blank(value) for value in values):
            used, given = (number_of(value, number) * factor for value in values)
            quarters.append((used, given))
    if not parts:
        raise FileProblem("no_rows")
    whole = 60 // layout.minutes
    found: list[MeterHours] = []
    for meter, by_hour in parts.items():
        hours = [
            Hour(
                hour,
                sum(p[0] for p in quarters) if use is not None else None,
                sum(p[1] for p in quarters) if give is not None else None,
            )
            for hour, quarters in sorted(by_hour.items())
            if len(quarters) == whole
        ]
        found.append(MeterHours(meter, hours, incomplete=len(by_hour) - len(hours)))
    return found


# --- guessing -----------------------------------------------------------------


def _find(header: Sequence[str], words: Collection[str], but: Collection[str] = ()) -> int | None:
    for index, name in enumerate(header):
        if any(word in name for word in words) and not any(word in name for word in but):
            return index
    return None


def shown(book: Book) -> dict[str, list[list[str]]]:
    """The first rows as text, for a person who describes the layout."""

    def text(value: object) -> str:
        if isinstance(value, datetime):
            return value.strftime("%d.%m.%Y %H:%M")
        if isinstance(value, date):
            return value.strftime("%d.%m.%Y")
        if isinstance(value, time):
            return value.strftime("%H:%M")
        return "" if value is None else _name_of(value)[:80]

    return {
        name: [[text(cell) for cell in row[:SHOWN_COLUMNS]] for row in rows[:SHOWN_ROWS]]
        for name, rows in book.items()
    }


def guess(book: Book, file_name: str, meters: Collection[str]) -> Draft:
    """By the usual words in the headings and the first rows below them."""
    for sheet, rows in book.items():
        for number, row in enumerate(rows[:SHOWN_ROWS], start=1):
            header = [plain(cell) for cell in row]
            day = _find(header, ("tarih", "date"))
            clock = _find(header, ("saat", "time", "zaman", "donem", "periyot"), ("tarih", "date"))
            wrong = ("reaktif", "reactive", "enduktif", "kapasitif", "toplam")
            use = _find(
                header, ("tuketim", "consumption", "cekis", "cekilen", "aktif"), (*wrong, "veri")
            )
            give = _find(header, ("uretim", "generation", "veris", "verilen"), wrong)
            if (day is None and clock is None) or (use is None and give is None):
                continue
            below = [r for r in rows[number : number + 200] if not all(_blank(c) for c in r)]
            return _guess_rows(sheet, number, header, below, (day, clock, use, give), meters)
    return Draft(sheet=next(iter(book), None))


def _guess_rows(
    sheet: str,
    number: int,
    header: list[str],
    below: list[Row],
    columns: tuple[int | None, int | None, int | None, int | None],
    meters: Collection[str],
) -> Draft:
    day, clock, use, give = columns
    if clock is None:
        day, clock = None, day  # one column holds both
    first = below[0] if below else ()
    meter = _find(header, ("sayac", "tesisat", "abone", "meter", "etso", "eic"))
    known = [i for i, cell in enumerate(first) if _name_of(_cell((cell,), 0)) in meters]
    meter = known[0] if known else meter
    times: list[int] = []
    numbered = day is not None
    ranges = False
    for row in below:
        cell = _cell(row, clock)
        numbered = numbered and (
            isinstance(cell, int) or (isinstance(cell, str) and cell.isdigit())
        )
        if day is None:
            parsed = _day(cell)
            cell = cell if isinstance(cell, datetime) else parsed[1] if parsed else None
        if when := _minutes(cell):
            times.append(when[0])
            ranges = ranges or when[1]
    minutes = 15 if any(t % 60 for t in times) else 60
    kind = Clock.START
    if numbered and below:
        periods = [int(_cell(row, clock)) for row in below]
        if min(periods) >= 1:
            kind = Clock.NUMBER
            minutes = 15 if max(periods) > 24 else 60
    elif times and not ranges and times[0] == minutes:
        kind = Clock.END  # a file begins with the first period of a day
    energy = header[use if use is not None else give or 0]
    return Draft(
        sheet=sheet,
        header_row=number,
        date=day,
        time=clock,
        consumption=use,
        generation=give,
        meter=meter,
        meter_from=MeterFrom.COLUMN if meter is not None else MeterFrom.CHOICE,
        unit="MWh" if "mwh" in energy else "kWh",
        minutes=minutes,
        clock=kind,
    )
