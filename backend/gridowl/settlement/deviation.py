# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The charge for leaving the schedule (KÜPST), unit by unit and hour by hour.

Board decision 14907 and article 110 (3) of the regulation (DUY); docs/integrations/epys.md. What
a unit should have done is its last KGÜP and the instructions. Secondary reserve is not known here.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.core.time import day_hours
from gridowl.generation import service as generation
from gridowl.market import service as market
from gridowl.market.service import ParameterKind as Kind
from gridowl.metering import service as metering
from gridowl.metering.models import Direction, LicenseType, Party, SettlementUnit, Technology
from gridowl.schedules import service as schedules
from gridowl.schedules.models import NoticeKind
from gridowl.settlement import imbalance, payments

DAY = timedelta(days=1)
NOTHING = 1e-6  # MWh


@dataclass(frozen=True)
class Hour:
    """Supply is positive, withdrawal negative; money to pay is negative."""

    hour: datetime
    planned_mwh: float
    instructed_mwh: float
    metered_mwh: float | None
    tolerated_mwh: float  # to either side
    outside_mwh: float | None  # beyond the tolerance, without a sign
    amount: float | None  # TRY; None without prices
    provisional: bool


@dataclass(frozen=True)
class UnitDay:
    unit: SettlementUnit
    day: date
    at_tpys: bool  # the schedule was seen at TPYS; otherwise what was approved here stands in
    planned: bool
    hours: list[Hour]  # none without a schedule

    @property
    def known(self) -> list[Hour]:
        return [hour for hour in self.hours if hour.outside_mwh is not None]

    @property
    def outside(self) -> list[Hour]:
        return [hour for hour in self.known if hour.outside_mwh]


@dataclass(frozen=True)
class Month:
    hours: int  # with schedule and energy
    hours_expected: int
    outside_hours: int
    outside_mwh: float
    amount: float | None  # None while a price of an hour outside is missing
    invoiced: float | None  # what the invoices of the month say


def _terms(session: Session, unit: SettlementUnit) -> tuple[Kind, Kind]:
    """Tolerance and share of the price; of several plants the largest decides."""
    if unit.direction is Direction.CONSUMPTION:
        return Kind.TOLERANCE_CONSUMPTION, Kind.DEVIATION_CONSUMPTION
    main = max(generation.notifying(session, unit.id), key=lambda plant: plant.installed_mw)
    if main.license_type is LicenseType.UNLICENSED:
        return Kind.TOLERANCE_UNLICENSED, Kind.DEVIATION_UNLICENSED
    solar = main.technology is Technology.SOLAR
    return Kind.TOLERANCE_SOLAR if solar else Kind.TOLERANCE_OTHER, Kind.DEVIATION_LICENSED


def outside(expected: float, metered: float, tolerance: float) -> float:
    """MWh beyond the tolerance. The decision writes the tolerance as a share of the schedule,
    which is negative for who withdraws; its size is meant."""
    beyond = abs(metered - expected) - tolerance * abs(expected)
    return beyond if beyond > NOTHING else 0.0


def _day(
    session: Session,
    unit: SettlementUnit,
    day: date,
    energy: dict[datetime, imbalance.Metered],
    rules: market.Rules,
) -> UnitDay | None:
    """None when the charge does not apply to the unit on the day."""
    if NoticeKind.SCHEDULE not in schedules.kinds(session, unit):
        return None
    numbers = [rules.on(kind, day) for kind in (*_terms(session, unit), Kind.DEVIATION_FLOOR)]
    tolerance, share, floor = numbers
    if tolerance is None or share is None or floor is None:
        return None
    plan = schedules.final(session, unit, day)
    if plan is None:
        return UnitDay(unit, day, at_tpys=False, planned=False, hours=[])
    moved = schedules.instructed(session, unit, day)
    rows: list[Hour] = []
    prices = market.hours(session, day_hours(day))
    for planned, change, public in zip(plan.megawatts, moved, prices, strict=True):
        metered = energy.get(public.hour)
        expected = planned + change  # MW over one hour
        beyond = outside(expected, metered.mwh, tolerance) if metered else None
        amount = None
        if beyond == 0:
            amount = 0.0
        elif beyond and public.ptf is not None and public.smf is not None:
            amount = -beyond * max(floor, public.ptf, public.smf) * share
        rows.append(
            Hour(
                hour=public.hour,
                planned_mwh=planned,
                instructed_mwh=change,
                metered_mwh=metered.mwh if metered else None,
                tolerated_mwh=tolerance * abs(expected),
                outside_mwh=beyond,
                amount=amount,
                provisional=bool(metered and metered.filled)
                or (public.ptf is not None and not public.ptf_final),
            )
        )
    return UnitDay(unit, day, plan.at_tpys, planned=True, hours=rows)


def of_days(session: Session, party: Party, first: date, last: date) -> list[UnitDay]:
    """Every unit and day of the span for which the participant answers and the charge exists."""
    rules = market.rules(session)
    days = [first + n * DAY for n in range((last - first).days + 1)]
    found: list[UnitDay] = []
    query = select(SettlementUnit).where(SettlementUnit.organization_id == party.organization_id)
    for unit in session.scalars(query.order_by(SettlementUnit.id)):
        mine = [day for day in days if metering.acting_party_id(session, unit, day) == party.id]
        if not mine:
            continue
        energy = imbalance.metered_of(session, party.id, unit, mine[0], mine[-1])
        rows = [_day(session, unit, day, energy, rules) for day in mine]
        found += [row for row in rows if row]
    return found


def of_month(session: Session, party: Party, period: date, last: date) -> Month | None:
    """Up to the last day; None when the charge applies to nothing in the month."""
    rows: Sequence[UnitDay] = of_days(session, party, period, last) if last >= period else []
    if not rows:
        return None
    amounts = [hour.amount for row in rows for hour in row.outside if hour.amount is not None]
    count = sum(len(row.outside) for row in rows)
    return Month(
        hours=sum(len(row.known) for row in rows),
        hours_expected=sum(len(day_hours(row.day)) for row in rows),
        outside_hours=count,
        outside_mwh=sum(hour.outside_mwh or 0.0 for row in rows for hour in row.outside),
        amount=sum(amounts) if len(amounts) == count else None,
        invoiced=payments.deviation_charged(session, party.id, period),
    )


def left_schedule(session: Session, organization_id: int, day: date) -> list[UnitDay]:
    """Units with hours outside the tolerance, once the day is measured as a whole."""
    query = select(Party).where(Party.organization_id == organization_id).order_by(Party.id)
    return [
        row
        for party in session.scalars(query)
        for row in of_days(session, party, day, day)
        if row.outside
        and len(row.known) == len(row.hours)
        and not any(hour.provisional for hour in row.outside)
    ]
