# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""What was really offered to the market without gridowl, for the time both run side by side.

Entered by a person or read from a workbook; never sent anywhere and never used by a forecast.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.connectors import meter_layout
from gridowl.connectors.meter_excel import FileProblem
from gridowl.connectors.meter_layout import Clock, Column, Layout, MeterFrom
from gridowl.core import audit
from gridowl.core.errors import Problem
from gridowl.core.export import Cell, Sheet, plain_name, sheets
from gridowl.core.models import Locale, User
from gridowl.core.time import MARKET_TZ, day_hours, market_day_period, next_month
from gridowl.metering.models import SettlementUnit
from gridowl.offers.lots import to_lots, to_mwh
from gridowl.offers.models import GivenOffer

MAX_LOTS = 100_000
_NOISE = 1e-6

_WORDS: dict[Locale, tuple[str, str, str, str]] = {
    Locale.TR: ("Tarih", "Saat", "Verilen teklif (MWh)", "verilen_teklifler"),
    Locale.EN: ("Day", "Hour", "Offer given (MWh)", "given_offers"),
}


def given_lots(
    session: Session, unit: SettlementUnit, first: date, last: date
) -> dict[date, list[int]]:
    g = GivenOffer
    query = select(g).where(g.settlement_unit_id == unit.id, g.day >= first, g.day <= last)
    return {row.day: row.lots for row in session.scalars(query)}


def _put(session: Session, unit: SettlementUnit, days: Mapping[date, list[int]]) -> list[date]:
    """The days that changed."""
    if not days:
        return []
    g = GivenOffer
    query = select(g).where(g.settlement_unit_id == unit.id, g.day >= min(days), g.day <= max(days))
    rows = {row.day: row for row in session.scalars(query)}
    changed: list[date] = []
    for day, lots in sorted(days.items()):
        row = rows.get(day)
        if row is None:
            row = GivenOffer(
                organization_id=unit.organization_id, settlement_unit_id=unit.id, day=day, lots=lots
            )
            session.add(row)
        elif row.lots == lots:
            continue
        else:
            row.lots = lots
        changed.append(day)
    return changed


def _log(session: Session, user: User, unit: SettlementUnit, action: str, days: list[date]) -> None:
    after = {"unit": unit.name, "days": [day.isoformat() for day in days]}
    audit.record(session, action, "given_offer", unit.id, user=user, after=after)


def put(
    session: Session, unit: SettlementUnit, day: date, lots: Sequence[int] | None, user: User
) -> None:
    """Enter the day, or take it back with None."""
    if lots is None:
        g = GivenOffer
        query = select(g).where(g.settlement_unit_id == unit.id, g.day == day)
        if row := session.scalar(query):
            session.delete(row)
            _log(session, user, unit, "delete", [day])
    else:
        if len(lots) != len(day_hours(day)):
            raise Problem("hours_incomplete", "an offer has one quantity per hour", field="lots")
        if changed := _put(session, unit, {day: list(lots)}):
            _log(session, user, unit, "update", changed)
    session.commit()


@dataclass(frozen=True)
class FileResult:
    days: int
    changed: int


def read_file(session: Session, unit: SettlementUnit, content: bytes, user: User) -> FileResult:
    """The workbook of `write_file`: day, hour and MWh in the first three columns. All or nothing;
    a day without any value is passed over."""

    def refuse(code: str, row: int | None = None) -> Problem:
        return Problem(code, f"row {row}" if row else code, status=422, field="file")

    try:
        book = meter_layout.open_book(content)
        rows = next(iter(book.values()))
        names = [str(cell or "").strip() for cell in (rows[0] if rows else ())[:3]]
        if len(names) < 3 or not all(names):
            raise refuse("missing_columns")
        day, hour, energy = (Column(index=i, name=name[:200]) for i, name in enumerate(names))
        layout = Layout(
            header_row=1,
            date=day,
            time=hour,
            consumption=energy,
            meter_from=MeterFrom.CHOICE,
            unit="kWh",  # taken as they are: the column is in MWh
            minutes=60,
            clock=Clock.START,
        )
        [found] = meter_layout.read(book, layout)
    except FileProblem as problem:
        raise refuse(problem.code, problem.row) from None
    days: dict[date, list[int]] = {}
    for row in found.hours:
        mwh = row.consumption or 0.0
        lots = to_lots(mwh)
        if lots > MAX_LOTS:
            raise refuse("bad_value")
        if abs(to_mwh(lots) - mwh) > _NOISE:
            raise refuse("not_a_lot")
        days.setdefault(market_day_period(row.hour)[0], []).append(lots)
    if not days:
        raise refuse("no_rows")
    if any(len(lots) != len(day_hours(day)) for day, lots in days.items()):
        raise refuse("hours_incomplete")
    if changed := _put(session, unit, days):
        _log(session, user, unit, "import", changed)
    session.commit()
    return FileResult(len(days), len(changed))


def write_file(
    session: Session, unit: SettlementUnit, month: date, locale: Locale
) -> tuple[str, bytes]:
    """Name and content: the month with what is known, to be filled in."""
    day_word, hour_word, energy, file = _WORDS[locale]
    end = next_month(month)
    known = given_lots(session, unit, month, end)
    rows: list[list[Cell]] = []
    for n in range((end - month).days):
        day = month.replace(day=n + 1)
        lots = known.get(day)
        for i, hour in enumerate(day_hours(day)):
            local = hour.astimezone(MARKET_TZ)
            value = to_mwh(lots[i]) if lots else None
            rows.append([f"{day:%d.%m.%Y}", f"{local:%H:%M}", value])
    content = sheets(Sheet(f"{month:%Y-%m}", [day_word, hour_word, energy], rows))
    return f"{file}_{month:%Y-%m}_{plain_name(unit.name)}.xlsx", content
