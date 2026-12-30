# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Outages, and how much power they leave a plant."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from itertools import pairwise

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from gridowl.core import records
from gridowl.core.errors import Problem
from gridowl.core.models import User
from gridowl.core.time import day_hours
from gridowl.generation.models import Outage, OutageReason
from gridowl.generation.schemas import OutageIn
from gridowl.metering.models import Plant

HOUR = timedelta(hours=1)


def save_outage(
    session: Session, data: OutageIn, user: User, outage_id: int | None = None
) -> Outage:
    if data.end_at and data.end_at <= data.start_at:
        raise Problem("invalid_period", "ends before it starts", status=422, field="end_at")
    plant = session.get(Plant, data.plant_id)
    if (
        plant
        and plant.organization_id == user.organization_id
        and data.available_mw > plant.installed_mw
    ):
        raise Problem(
            "above_installed", "more than the installed power", status=422, field="available_mw"
        )
    if outage_id is None:
        return records.create(session, Outage, data, user)
    return records.update(session, Outage, outage_id, data, user)


def _mean_in_hour(hour: datetime, installed: float, outages: Sequence[Outage]) -> float:
    """Mean power over the hour; at each moment the lowest of the outages counts."""
    end = hour + HOUR
    active = [o for o in outages if o.start_at < end and (o.end_at is None or o.end_at > hour)]
    if not active:
        return installed
    limits = [t for o in active for t in (o.start_at, o.end_at) if t and hour < t < end]
    cuts = sorted({hour, *limits, end})
    energy = 0.0
    for start, stop in pairwise(cuts):
        lowest = min(
            (
                o.available_mw
                for o in active
                if o.start_at <= start and (o.end_at is None or o.end_at >= stop)
            ),
            default=installed,
        )
        energy += min(lowest, installed) * ((stop - start) / HOUR)
    return energy


def available(session: Session, plant: Plant, hours: Sequence[datetime]) -> list[float]:
    """MW the plant can give in each of the hours, given in order."""
    if not hours:
        return []
    outages = _outages(session, plant, hours)
    return [_mean_in_hour(hour, plant.installed_mw, outages) for hour in hours]


def _outages(session: Session, plant: Plant, hours: Sequence[datetime]) -> Sequence[Outage]:
    query = select(Outage).where(
        Outage.plant_id == plant.id,
        ~Outage.withdrawn,
        Outage.start_at < hours[-1] + HOUR,
        or_(Outage.end_at.is_(None), Outage.end_at > hours[0]),
    )
    return session.scalars(query).all()


@dataclass(frozen=True)
class UnitHour:
    """What a unit can give in an hour, and why it is less than its installed power."""

    megawatts: Decimal
    lacking: dict[OutageReason | None, Decimal]  # None: more than one reason in the hour


def _kilowatts(megawatts: float) -> int:
    """Down, never above what is there."""
    return math.floor(megawatts * 1000 + 1e-6)


def unit_availability(session: Session, plants: Sequence[Plant], day: date) -> list[UnitHour]:
    """The sum of the plants for periods 1..24, in whole kW."""
    found: list[UnitHour] = []
    given = [(plant, _outages(session, plant, day_hours(day))) for plant in plants]
    for hour in day_hours(day):
        total, lacking = 0, dict[OutageReason | None, Decimal]()
        for plant, outages in given:
            mw = _kilowatts(_mean_in_hour(hour, plant.installed_mw, outages))
            total += mw
            if missing := _kilowatts(plant.installed_mw) - mw:
                reasons = {
                    o.reason
                    for o in outages
                    if o.start_at < hour + HOUR and (o.end_at is None or o.end_at > hour)
                }
                reason = reasons.pop() if len(reasons) == 1 else None
                lacking[reason] = lacking.get(reason, Decimal(0)) + Decimal(missing) / 1000
        found.append(UnitHour(Decimal(total) / 1000, lacking))
    return found


def availability(session: Session, plant: Plant, day: date) -> list[float]:
    """MW for periods 1..24 of a market day."""
    return available(session, plant, day_hours(day))
