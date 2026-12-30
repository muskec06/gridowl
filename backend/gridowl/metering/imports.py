# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Import of meter workbooks: check, preview, and store on confirmation."""

from calendar import monthrange
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from gridowl.connectors import meter_excel
from gridowl.connectors.meter_excel import ExcelHour, FileName, FileProblem
from gridowl.core import audit, records
from gridowl.core.models import User
from gridowl.metering import gaps, readings
from gridowl.metering.models import Direction, Meter, Quality
from gridowl.metering.readings import HourValue, StoreResult

SOURCE = "excel"


@dataclass
class FileReport:
    """What one file contains and what storing it changes, or why it cannot be used."""

    file_name: str
    problem: str | None = None
    problem_row: int | None = None
    external_id: str | None = None
    meter_id: int | None = None
    meter_name: str | None = None
    year: int | None = None
    month: int | None = None
    new: int = 0
    changed: int = 0
    unchanged: int = 0
    not_arrived: int = 0
    total_mwh: float = 0.0


@dataclass
class _Parsed:
    report: FileReport
    meter: Meter
    name: FileName
    hours: list[ExcelHour] = field(default_factory=list[ExcelHour])


def _parse(
    files: Sequence[tuple[str, bytes]], meters: dict[str, Meter]
) -> tuple[list[FileReport], list[_Parsed]]:
    reports: list[FileReport] = []
    parsed: list[_Parsed] = []
    seen: set[FileName] = set()
    for file_name, content in files:
        report = FileReport(file_name)
        reports.append(report)
        try:
            name = meter_excel.parse_name(file_name)
            report.external_id, report.year, report.month = name.meter_id, name.year, name.month
            meter = meters.get(name.meter_id)
            if meter is None:
                raise FileProblem("unknown_meter")
            report.meter_id, report.meter_name = meter.id, meter.name
            if name in seen:
                raise FileProblem("repeated_file")
            seen.add(name)
            parsed.append(_Parsed(report, meter, name, meter_excel.parse(content, name)))
        except FileProblem as problem:
            report.problem, report.problem_row = problem.code, problem.row
    return reports, parsed


def _known_hours(item: _Parsed, parsed: list[_Parsed], now: datetime) -> list[ExcelHour]:
    past = [h for h in item.hours if h.hour + timedelta(hours=1) <= now]
    if item.meter.kind is Direction.GENERATION:
        return past  # a plant's 0 is a normal value
    others = [
        p.hours
        for p in parsed
        if p is not item
        and p.meter.kind is Direction.CONSUMPTION
        and (p.name.year, p.name.month) == (item.name.year, item.name.month)
    ]
    return meter_excel.arrived(past, others)


def import_workbooks(
    session: Session,
    files: Sequence[tuple[str, bytes]],
    user: User,
    now: datetime,
    *,
    confirm: bool,
) -> list[FileReport]:
    """Report per file. With `confirm` the good files are stored in one transaction."""
    meters = {m.external_id: m for m in records.list_own(session, Meter, user)}
    reports, parsed = _parse(files, meters)
    total = StoreResult()
    for item in parsed:
        known = _known_hours(item, parsed, now)
        factor = item.meter.multiplier / 1000
        values = [
            HourValue(
                h.hour,
                round(h.consumption_kwh * factor, 9),
                round(h.generation_kwh * factor, 9),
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
        for item in sorted(parsed, key=lambda p: (p.name.year, p.name.month)):
            first = date(item.name.year, item.name.month, 1)
            last = first + timedelta(days=monthrange(first.year, first.month)[1] - 1)
            gaps.fill_gaps(session, item.meter, first, last, now)
        audit.record(
            session,
            "import",
            "meter_reading",
            user=user,
            after={
                "files": [p.report.file_name for p in parsed],
                "new": total.new,
                "changed": total.changed,
            },
        )
        session.commit()
    return reports
