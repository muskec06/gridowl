# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Import of meter workbooks: check, preview, and store on confirmation."""

import re
from calendar import monthrange
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from gridowl.connectors import meter_excel, meter_layout
from gridowl.connectors.meter_excel import ExcelHour, FileProblem
from gridowl.connectors.meter_layout import Book, Hour, Layout, MeterFrom, MeterHours
from gridowl.core import audit, records
from gridowl.core.models import User
from gridowl.core.time import market_day_period
from gridowl.metering import gaps, readings
from gridowl.metering.models import Direction, ImportLayout, Meter, Quality
from gridowl.metering.readings import HourValue, StoreResult

SOURCE = "excel"


@dataclass
class FileReport:
    """What a file contains of one meter and what storing it changes, or why it cannot be used."""

    file_name: str
    layout: str | None = None  # name of the described layout; None: the built-in one
    problem: str | None = None
    problem_row: int | None = None
    external_id: str | None = None
    meter_id: int | None = None
    meter_name: str | None = None
    first: date | None = None
    last: date | None = None
    new: int = 0
    changed: int = 0
    unchanged: int = 0
    not_arrived: int = 0
    incomplete: int = 0  # hours without some of their quarters
    total_mwh: float = 0.0


@dataclass
class _Parsed:
    report: FileReport
    meter: Meter
    first: date
    last: date
    zero_missing: bool
    hours: list[Hour] = field(default_factory=list[Hour])


@dataclass(frozen=True)
class Described:
    """A layout with its name; without a name it is being tried."""

    name: str
    layout: Layout


def _built_in(file_name: str, content: bytes, meters: Mapping[str, Meter]) -> _Parsed:
    report = FileReport(file_name)
    try:
        name = meter_excel.parse_name(file_name)
        report.external_id = name.meter_id
        first = date(name.year, name.month, 1)
        last = first.replace(day=monthrange(name.year, name.month)[1])
        report.first, report.last = first, last
        meter = meters.get(name.meter_id)
        if meter is None:
            raise FileProblem("unknown_meter")
        report.meter_id, report.meter_name = meter.id, meter.name
        rows: list[ExcelHour] = meter_excel.parse(content, name)
    except FileProblem as problem:
        raise _Refused(report, problem) from None
    hours = [Hour(h.hour, h.consumption_kwh, h.generation_kwh) for h in rows]
    return _Parsed(report, meter, first, last, True, hours)


class _Refused(Exception):
    def __init__(self, report: FileReport, problem: FileProblem):
        super().__init__(problem.code)
        report.problem, report.problem_row = problem.code, problem.row
        self.report = report


def _in_name(file_name: str, meters: Mapping[str, Meter]) -> str | None:
    """The one meter whose number stands in the name of the file."""
    found = [
        number
        for number in meters
        if re.search(rf"(?<![0-9A-Za-z]){re.escape(number)}(?![0-9A-Za-z])", file_name)
    ]
    return found[0] if len(found) == 1 else None


def _span(part: MeterHours) -> tuple[date, date]:
    return market_day_period(part.hours[0].hour)[0], market_day_period(part.hours[-1].hour)[0]


def _part(
    report: FileReport, part: MeterHours, layout: Layout, meters: Mapping[str, Meter]
) -> _Parsed:
    report.incomplete = part.incomplete
    meter = meters.get(report.external_id or "")
    if meter is None:
        raise _Refused(report, FileProblem("unknown_meter"))
    report.meter_id, report.meter_name = meter.id, meter.name
    if not part.hours:
        raise _Refused(report, FileProblem("no_whole_hour"))
    first, last = _span(part)
    report.first, report.last = first, last
    return _Parsed(report, meter, first, last, layout.zero_missing, part.hours)


def _described(
    file_name: str,
    content: bytes,
    layouts: Sequence[Described],
    meters: Mapping[str, Meter],
    chosen: Mapping[str, int],
) -> list[_Parsed | FileReport]:
    """One entry per meter of the file."""
    report = FileReport(file_name)
    try:
        book: Book = meter_layout.open_book(content)
        found = next((d for d in layouts if meter_layout.fits(book, d.layout)), None)
        if found is None:
            raise FileProblem("unknown_layout")
        report.layout = found.name
        parts = meter_layout.read(book, found.layout)
    except FileProblem as problem:
        return [_Refused(report, problem).report]
    entries: list[_Parsed | FileReport] = []
    for part in parts:
        number = part.meter
        own = FileReport(file_name, layout=found.name)
        if found.layout.meter_from is MeterFrom.FILE_NAME:
            number = _in_name(file_name, meters)
        elif found.layout.meter_from is MeterFrom.CHOICE:
            by_id = {meter.id: name for name, meter in meters.items()}
            number = by_id.get(chosen.get(file_name, 0))
            if number is None:
                if part.hours:  # enough to see that the layout is right
                    own.first, own.last = _span(part)
                own.incomplete = part.incomplete
                entries.append(_Refused(own, FileProblem("choose_meter")).report)
                continue
        own.external_id = number
        try:
            entries.append(_part(own, part, found.layout, meters))
        except _Refused as refused:
            entries.append(refused.report)
    return entries


def _parse(
    files: Sequence[tuple[str, bytes]],
    meters: Mapping[str, Meter],
    layouts: Sequence[Described],
    trying: bool,
    chosen: Mapping[str, int],
) -> tuple[list[FileReport], list[_Parsed]]:
    reports: list[FileReport] = []
    parsed: list[_Parsed] = []
    seen: set[tuple[int, datetime]] = set()
    for file_name, content in files:
        if not trying and meter_excel.is_name(file_name):
            try:
                entries = [_built_in(file_name, content, meters)]
            except _Refused as refused:
                entries = [refused.report]
        else:
            entries = _described(file_name, content, layouts, meters, chosen)
        for entry in entries:
            if isinstance(entry, FileReport):
                reports.append(entry)
                continue
            reports.append(entry.report)
            mine = {(entry.meter.id, hour.hour) for hour in entry.hours}
            if mine & seen:
                entry.report.problem = "repeated_file"
                continue
            seen |= mine
            parsed.append(entry)
    return reports, parsed


def _known_hours(item: _Parsed, parsed: list[_Parsed], now: datetime) -> list[Hour]:
    past = [h for h in item.hours if h.hour + timedelta(hours=1) <= now]
    if item.meter.kind is Direction.GENERATION or not item.zero_missing:
        return past  # a plant's 0 is a normal value
    others = [
        p.hours
        for p in parsed
        if p is not item and p.meter.kind is Direction.CONSUMPTION and p.zero_missing
    ]
    return meter_excel.arrived(past, others)


def layouts_of(session: Session, user: User) -> list[Described]:
    """The newest first: it is the likeliest when two fit."""
    rows = reversed(records.list_own(session, ImportLayout, user))
    return [Described(row.name, Layout.model_validate(row.spec)) for row in rows]


def import_workbooks(
    session: Session,
    files: Sequence[tuple[str, bytes]],
    user: User,
    now: datetime,
    *,
    confirm: bool,
    trial: Layout | None = None,
    chosen: Mapping[str, int] | None = None,
) -> list[FileReport]:
    """Report per file and meter. With `confirm` the good ones are stored in one transaction.
    `trial` is a layout that is being described; `chosen` names the meter of a file by its id."""
    meters = {m.external_id: m for m in records.list_own(session, Meter, user)}
    layouts = [Described("", trial)] if trial else layouts_of(session, user)
    reports, parsed = _parse(files, meters, layouts, trial is not None, chosen or {})
    total = StoreResult()
    for item in parsed:
        known = _known_hours(item, parsed, now)
        factor = item.meter.multiplier / 1000
        values = [
            HourValue(
                h.hour,
                None if h.consumption is None else round(h.consumption * factor, 9),
                None if h.generation is None else round(h.generation * factor, 9),
                Quality.MEASURED,
            )
            for h in known
        ]
        if confirm:
            result = readings.store(session, item.meter, values, SOURCE)
        else:
            result = readings.compare(session, item.meter.id, values)
        total += result
        report = item.report
        report.new, report.changed, report.unchanged = result.new, result.changed, result.unchanged
        report.not_arrived = len(item.hours) - len(known)
        report.total_mwh = sum((v.consumption_mwh or 0) + (v.generation_mwh or 0) for v in values)
    if confirm and parsed:
        for item in sorted(parsed, key=lambda p: p.first):
            gaps.fill_gaps(session, item.meter, item.first, item.last, now)
        audit.record(
            session,
            "import",
            "meter_reading",
            user=user,
            after={
                "files": sorted({p.report.file_name for p in parsed}),
                "new": total.new,
                "changed": total.changed,
            },
        )
        session.commit()
    return reports
