# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Day types: the public holidays of Türkiye and what an organization changed in them."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.core import audit, records
from gridowl.core.models import User
from gridowl.forecast.models import DayType, HolidayChange

DAY = timedelta(days=1)

_FIXED = {
    (1, 1): "new_year",
    (4, 23): "children",
    (5, 1): "labour",
    (5, 19): "youth",
    (7, 15): "democracy",
    (8, 30): "victory",
    (10, 29): "republic",
}
# First days of the religious holidays. Later years are not published yet: an organization adds
# them as changes, or this table grows with a new version.
_RAMADAN = {  # three days
    date(2020, 5, 24),
    date(2021, 5, 13),
    date(2022, 5, 2),
    date(2023, 4, 21),
    date(2024, 4, 10),
    date(2025, 3, 30),
    date(2026, 3, 20),
    date(2027, 3, 9),
}
_SACRIFICE = {  # four days
    date(2020, 7, 31),
    date(2021, 7, 20),
    date(2022, 7, 9),
    date(2023, 6, 28),
    date(2024, 6, 16),
    date(2025, 6, 6),
    date(2026, 5, 27),
    date(2027, 5, 16),
}
FIRST_YEAR, LAST_YEAR = 2020, 2027  # years with religious holidays in the tables above


@dataclass(frozen=True)
class SpecialDay:
    day: date
    type: DayType
    code: str | None  # names a built-in holiday; the user interface has the text
    name: str | None = None  # given by the organization
    changed: bool = False


def _religious(starts: set[date], length: int, code: str) -> dict[date, SpecialDay]:
    days: dict[date, SpecialDay] = {}
    for first in starts:
        days[first - DAY] = SpecialDay(first - DAY, DayType.EVE, code)
        days[first] = SpecialDay(first, DayType.FIRST_DAY, code)
        for n in range(1, length):
            days[first + n * DAY] = SpecialDay(first + n * DAY, DayType.RELIGIOUS, code)
    return days


_MOVING = _religious(_RAMADAN, 3, "ramadan") | _religious(_SACRIFICE, 4, "sacrifice")


def built_in(day: date) -> SpecialDay | None:
    """The religious holiday wins where it meets a fixed one, except that an eve does not."""
    moving = _MOVING.get(day)
    code = _FIXED.get((day.month, day.day))
    if code and (moving is None or moving.type is DayType.EVE):
        kind = DayType.NEW_YEAR if code == "new_year" else DayType.FIXED
        return SpecialDay(day, kind, code)
    return moving


def _is_off(day: date, special: Mapping[date, SpecialDay]) -> bool:
    found = special.get(day)
    # a weekend stays a day off even when the calendar calls it an eve
    return day.weekday() >= 5 or (found is not None and found.type.is_holiday)


def special_days(
    session: Session, organization_id: int, first: date, last: date
) -> list[SpecialDay]:
    """Every day of first..last that is not normal, or that the organization has changed."""
    rows = session.scalars(
        select(HolidayChange).where(
            HolidayChange.organization_id == organization_id,
            HolidayChange.day >= first - DAY,
            HolidayChange.day <= last + DAY,
        )
    )
    days = [first + n * DAY for n in range(-1, (last - first).days + 2)]
    special = {day: found for day in days if (found := built_in(day))}
    special |= {row.day: SpecialDay(row.day, row.type, None, row.name, True) for row in rows}
    for day in days[1:-1]:
        if day in special or _is_off(day, special):
            continue
        before, after = day - DAY, day + DAY
        # Friday to Monday is not a bridge: one side has to be a holiday
        holiday = any(d in special and special[d].type.is_holiday for d in (before, after))
        if holiday and _is_off(before, special) and _is_off(after, special):
            special[day] = SpecialDay(day, DayType.BRIDGE, None)
    return [special[day] for day in sorted(special) if first <= day <= last]


def day_types(
    session: Session, organization_id: int, first: date, last: date
) -> dict[date, DayType]:
    """Type of every day of first..last."""
    types = {first + n * DAY: DayType.NORMAL for n in range((last - first).days + 1)}
    return types | {s.day: s.type for s in special_days(session, organization_id, first, last)}


def _change(session: Session, day: date, user: User) -> HolidayChange | None:
    return session.scalar(
        select(HolidayChange).where(
            HolidayChange.organization_id == user.organization_id, HolidayChange.day == day
        )
    )


def change_day(session: Session, day: date, type_: DayType, name: str | None, user: User) -> None:
    row = _change(session, day, user)
    before = records.snapshot(row) if row else None
    if row is None:
        row = HolidayChange(organization_id=user.organization_id, day=day)
        session.add(row)
    row.type, row.name = type_, name
    audit.record(
        session, "update", "holiday", day, user=user, before=before, after=records.snapshot(row)
    )
    session.commit()


def restore_day(session: Session, day: date, user: User) -> None:
    """Back to the built-in calendar."""
    row = _change(session, day, user)
    if row:
        audit.record(session, "restore", "holiday", day, user=user, before=records.snapshot(row))
        session.delete(row)
        session.commit()
