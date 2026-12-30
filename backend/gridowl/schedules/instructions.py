# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Instructions of the system operator, as TPYS holds them."""

from collections.abc import Sequence
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gridowl.connectors.base import Instruction, Regulation
from gridowl.core.time import day_hours, day_start
from gridowl.metering.models import SettlementUnit
from gridowl.schedules.models import UnitInstruction

DAY, HOUR = timedelta(days=1), timedelta(hours=1)


def _begin_on(session: Session, unit: SettlementUnit, day: date) -> list[UnitInstruction]:
    row = UnitInstruction
    query = select(row).where(
        row.settlement_unit_id == unit.id,
        row.current,
        row.start_at >= day_start(day),
        row.start_at < day_start(day + DAY),
    )
    return list(session.scalars(query))


def _next_version(session: Session, unit: SettlementUnit, number: str) -> int:
    row = UnitInstruction
    query = select(func.max(row.version)).where(
        row.settlement_unit_id == unit.id, row.number == number
    )
    return (session.scalar(query) or 0) + 1


def store(
    session: Session,
    unit: SettlementUnit,
    day: date,
    found: Sequence[Instruction],
    now: datetime,
) -> tuple[int, int]:
    """New and changed ones among all that begin on the day. A changed one becomes the current
    version and the old one stays; one that TPYS no longer has is only no longer current."""
    known = {row.number: row for row in _begin_on(session, unit, day)}
    given = {one.number: one for one in found}
    new = changed = 0
    for number, row in known.items():
        one = given.get(number)
        same = one and (one.regulation, one.start, one.end, float(one.megawatts)) == (
            row.regulation,
            row.start_at,
            row.end_at,
            row.megawatts,
        )
        if same:
            del given[number]
        else:
            row.current = False
            changed += 1
    session.flush()  # before new versions take their place in the index
    for number, one in given.items():
        new += number not in known
        session.add(
            UnitInstruction(
                organization_id=unit.organization_id,
                settlement_unit_id=unit.id,
                number=number,
                version=_next_version(session, unit, number),
                current=True,
                regulation=one.regulation,
                start_at=one.start,
                end_at=one.end,
                megawatts=float(one.megawatts),
                received_at=now,
            )
        )
    session.flush()
    return new, changed


def of_day(session: Session, unit: SettlementUnit, day: date) -> list[UnitInstruction]:
    """Those that touch the day, in the order of their beginning."""
    row = UnitInstruction
    query = select(row).where(
        row.settlement_unit_id == unit.id,
        row.current,
        row.start_at < day_start(day + DAY),
        row.end_at > day_start(day),
    )
    return list(session.scalars(query.order_by(row.start_at, row.number)))


def mean_change(rows: Sequence[UnitInstruction], day: date) -> list[float]:
    """MW by which the instructions move the mean power of each hour; less is negative."""
    change: list[float] = []
    for hour in day_hours(day):
        total = 0.0
        for row in rows:
            share = (min(row.end_at, hour + HOUR) - max(row.start_at, hour)) / HOUR
            sign = 1 if row.regulation is Regulation.UP else -1
            total += sign * row.megawatts * max(share, 0.0)
        change.append(round(total, 3))
    return change
