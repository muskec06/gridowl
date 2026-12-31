# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Imbalance of a participant, hour by hour: what it got or gave without having traded it.

Regulation (DUY), article 111: supply - withdrawal + purchases - sales + instructed decreases -
instructed increases. Bilateral contracts and intraday trades are not known here, and the hours of
a balance group are not netted.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from gridowl.connectors.base import SystemDirection
from gridowl.core.time import day_hours, day_start, market_day_period, next_month
from gridowl.market import service as market
from gridowl.metering import service as metering
from gridowl.metering.models import (
    Direction,
    LicenseType,
    Meter,
    MeterReading,
    Party,
    Plant,
    Quality,
    SettlementUnit,
)
from gridowl.offers import service as offers
from gridowl.schedules import service as schedules
from gridowl.settlement import comparison
from gridowl.settlement.imbalance_price import price
from gridowl.settlement.models import SettledMeter, SettledReading

DAY = timedelta(days=1)
NOTHING = 1e-9  # MWh


@dataclass(frozen=True)
class Hour:
    hour: datetime
    matched_mwh: float | None  # purchase positive, sale negative
    metered_mwh: float | None  # supply positive, withdrawal negative
    approved: bool  # metered is the approved energy with losses, not the own reading
    instructed_mwh: float  # more is positive
    imbalance_mwh: float | None  # surplus positive, shortage negative
    ptf: float | None
    smf: float | None
    direction: SystemDirection | None
    price: float | None  # TRY/MWh
    amount: float | None  # TRY; to receive positive, to pay negative
    cost: float | None  # TRY, against having traded the same energy at the PTF
    filled: bool  # a reading stands in for a late one
    ptf_final: bool

    @property
    def provisional(self) -> bool:
        return self.filled or (self.ptf is not None and not self.ptf_final)


@dataclass(frozen=True)
class Day:
    day: date
    from_offers: bool  # no matching result here: the approved offers stand in for it
    lacking: list[str]  # units without an approved offer, when offers stand in
    hours: list[Hour]


@dataclass(frozen=True)
class Metered:
    """Of a unit in an hour: supply positive, withdrawal negative."""

    mwh: float
    approved: bool
    filled: bool


def traded_units(session: Session, organization_id: int) -> list[SettlementUnit]:
    """Without the units that hold unlicensed plants only: these are not offered (D-015)."""
    u = SettlementUnit
    query = select(u).where(u.organization_id == organization_id).order_by(u.id)
    licenses: dict[int | None, set[LicenseType]] = {}
    rows = session.execute(
        select(Plant.settlement_unit_id, Plant.license_type).where(
            Plant.organization_id == organization_id
        )
    )
    for unit_id, license_type in rows:
        licenses.setdefault(unit_id, set()).add(license_type)
    return [
        unit for unit in session.scalars(query) if licenses.get(unit.id) != {LicenseType.UNLICENSED}
    ]


def participants(session: Session, organization_id: int, day: date) -> list[Party]:
    """Who has an imbalance on the day."""
    units = traded_units(session, organization_id)
    ids = {metering.acting_party_id(session, unit, day) for unit in units}
    return [session.get_one(Party, party_id) for party_id in sorted(ids)]


def _own(
    session: Session, meters: Sequence[Meter], start: datetime, end: datetime
) -> dict[datetime, Metered]:
    """Hours in which every meter has a value."""
    r = MeterReading
    value = case((Meter.kind == Direction.CONSUMPTION, -r.consumption_mwh), else_=r.generation_mwh)
    query = (
        select(
            r.hour,
            func.count(value),
            func.sum(value),
            func.sum(case((r.quality == Quality.FILLED, 1), else_=0)),
        )
        .join(Meter, Meter.id == r.meter_id)
        .where(
            r.meter_id.in_([meter.id for meter in meters]),
            r.current,
            r.hour >= start,
            r.hour < end,
        )
        .group_by(r.hour)
    )
    return {
        hour: Metered(mwh, approved=False, filled=filled > 0)
        for hour, count, mwh, filled in session.execute(query)
        if count == len(meters)
    }


def _approved(
    session: Session, party_id: int, meters: Sequence[Meter], month: date
) -> dict[datetime, Metered]:
    """The same from the settlement that counts, with losses; empty unless it has them all."""
    known = comparison.history(session, party_id, month)
    codes = {meter.code for meter in meters if meter.code}
    if not known or len(codes) < len(meters):
        return {}
    m, r = SettledMeter, SettledReading
    query = (
        select(
            r.hour,
            func.count(),
            func.sum(r.settled_generation_mwh - r.settled_consumption_mwh),
        )
        .join(m, m.id == r.settled_meter_id)
        .where(m.settlement_id == known[0].id, m.code.in_(codes))
        .group_by(r.hour)
    )
    return {
        hour: Metered(mwh, approved=True, filled=False)
        for hour, count, mwh in session.execute(query)
        if count == len(meters)
    }


def metered_of(
    session: Session, party_id: int, unit: SettlementUnit, first: date, last: date
) -> dict[datetime, Metered]:
    query = select(Meter).where(Meter.settlement_unit_id == unit.id, Meter.active)
    meters = list(session.scalars(query))
    if not meters:
        return {}
    found = _own(session, meters, day_start(first), day_start(last + DAY))
    month = first.replace(day=1)
    while month <= last:
        found |= _approved(session, party_id, meters, month)
        month = next_month(month)
    return found


def _sum(parts: Sequence[Metered | None]) -> Metered | None:
    known = [part for part in parts if part]
    if not known or len(known) < len(parts):
        return None
    return Metered(
        sum(part.mwh for part in known),
        approved=all(part.approved for part in known),
        filled=any(part.filled for part in known),
    )


def settle(
    public: market.MarketHour,
    matched: float | None,
    metered: Metered | None,
    instructed: float,
    rules: market.Rules,
) -> Hour:
    """Of one hour: what lacked or was left over, and what it costs."""
    imbalance = worth = amount = cost = None
    if matched is not None and metered:
        imbalance = matched + metered.mwh - instructed
        if abs(imbalance) < NOTHING:
            imbalance = amount = cost = 0.0
        elif public.ptf is not None and public.smf is not None and public.direction:
            worth = price(
                market_day_period(public.hour)[0],
                rules,
                surplus=imbalance > 0,
                ptf=public.ptf,
                smf=public.smf,
                direction=public.direction,
            )
            if worth is not None:
                amount = imbalance * worth
                cost = imbalance * public.ptf - amount
    return Hour(
        hour=public.hour,
        matched_mwh=matched,
        metered_mwh=metered.mwh if metered else None,
        approved=metered is not None and metered.approved,
        instructed_mwh=instructed,
        imbalance_mwh=imbalance,
        ptf=public.ptf,
        smf=public.smf,
        direction=public.direction,
        price=worth,
        amount=amount,
        cost=cost,
        filled=metered is not None and metered.filled,
        ptf_final=public.ptf_final,
    )


def of_days(session: Session, party: Party, first: date, last: date) -> list[Day]:
    """Every day of the span on which the participant acts for a unit."""
    units = traded_units(session, party.organization_id)
    rules = market.rules(session)
    metered: dict[int, dict[datetime, Metered]] = {}
    found: list[Day] = []
    for n in range((last - first).days + 1):
        day = first + n * DAY
        mine = [u for u in units if metering.acting_party_id(session, u, day) == party.id]
        if not mine:
            continue
        for unit in mine:
            if unit.id not in metered:
                metered[unit.id] = metered_of(session, party.id, unit, first, last)
        position = offers.position(session, party.id, mine, day)
        change = [schedules.instructed(session, unit, day) for unit in mine]
        hours = day_hours(day)
        rows = [
            settle(
                public,
                position.mwh[i],
                _sum([metered[unit.id].get(hour) for unit in mine]),
                sum(unit_change[i] for unit_change in change),
                rules,
            )
            for i, (hour, public) in enumerate(
                zip(hours, market.hours(session, hours), strict=True)
            )
        ]
        lacking = [unit.name for unit in position.lacking]
        found.append(Day(day, position.from_offers, lacking, rows))
    return found
