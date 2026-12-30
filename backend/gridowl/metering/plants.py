# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""What a plant produced, and whether that is normal for it. The sums are those of readings.py."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gridowl.core.time import day_start, market_day_period
from gridowl.metering import gaps, readings
from gridowl.metering.models import Direction, Meter, MeterReading, Plant
from gridowl.metering.readings import Bucket, Step

DAY = timedelta(days=1)
HOUR = timedelta(hours=1)
NORMAL_DAYS = 30
ENOUGH = 0.9  # share of hours that a mean needs to be held against another
NOISE = 1e-6  # MWh; rounding of a meter is not output above the limit


def meters_of(session: Session, plant: Plant) -> list[Meter]:
    """The plant's own meter. Without one the meters of its settlement unit, unless another plant
    shares the unit: then nobody can say whose energy it is."""
    if plant.meter_id is not None:
        return [session.get_one(Meter, plant.meter_id)]
    if plant.settlement_unit_id is None:
        return []
    unit = plant.settlement_unit_id
    sharing = session.scalars(select(Plant.id).where(Plant.settlement_unit_id == unit)).all()
    if len(sharing) > 1:
        return []
    query = select(Meter).where(
        Meter.settlement_unit_id == unit, Meter.active, Meter.kind == Direction.GENERATION
    )
    return list(session.scalars(query.order_by(Meter.id)))


@dataclass(frozen=True)
class PlantStatus:
    plant_id: int
    metered: bool  # whether there is a meter to look at
    last_hour: datetime | None  # newest hour that every meter has
    last_mwh: float | None
    late: bool
    today_mwh: float | None
    month_mwh: float | None
    stand_ins: bool  # the month has filled hours
    factor: float | None  # capacity factor of the last 30 whole days, 0 to 1
    year_ago: float | None  # of the same days a year earlier


def _one(session: Session, ids: Sequence[int], first: date, last: date, step: Step) -> Bucket:
    return readings.total(session, ids, first, last, step)[0]


def _factor(
    session: Session, plant: Plant, ids: Sequence[int], first: date, last: date
) -> float | None:
    """Energy against what the installed power could have made in the hours that are known."""
    days = readings.total(session, ids, first, last, Step.DAY)
    known = sum(day.present for day in days) / len(ids)
    if known < ENOUGH * 24 * len(days) or plant.installed_mw <= 0:
        return None
    return sum(day.generation_mwh or 0.0 for day in days) / (plant.installed_mw * known)


def status(session: Session, plant: Plant, now: datetime) -> PlantStatus:
    meters = meters_of(session, plant)
    if not meters:
        return PlantStatus(plant.id, False, None, None, False, None, None, False, None, None)
    ids = [meter.id for meter in meters]
    today = market_day_period(now)[0]
    seen = gaps.status(session, meters, now)
    last_hours = [row.last_hour for row in seen if row.last_hour]
    last_hour = min(last_hours) if len(last_hours) == len(meters) else None
    last_mwh = None
    if last_hour:
        rows = [readings.values(session, i, last_hour, last_hour + HOUR) for i in ids]
        last_mwh = sum(row.generation_mwh or 0.0 for found in rows for row in found)
    month = _one(session, ids, today.replace(day=1), today, Step.MONTH)
    first, last = today - NORMAL_DAYS * DAY, today - DAY
    year = timedelta(days=365)
    return PlantStatus(
        plant_id=plant.id,
        metered=True,
        last_hour=last_hour,
        last_mwh=last_mwh,
        late=any(row.late for row in seen),
        today_mwh=_one(session, ids, today, today, Step.DAY).generation_mwh,
        month_mwh=month.generation_mwh,
        stand_ins=month.filled > 0,
        factor=_factor(session, plant, ids, first, last),
        year_ago=_factor(session, plant, ids, first - year, last - year),
    )


@dataclass(frozen=True)
class PlantBucket:
    bucket: Bucket
    above: int  # hours with more energy than the installed power can make


def generation(
    session: Session, plant: Plant, first: date, last: date, step: Step
) -> list[PlantBucket]:
    ids = [meter.id for meter in meters_of(session, plant)]
    if not ids:
        return []
    r = MeterReading
    energy = func.sum(r.generation_mwh)
    hours = session.scalars(
        select(r.hour)
        .where(r.meter_id.in_(ids), r.current)
        .where(r.hour >= day_start(first), r.hour < day_start(last + DAY))
        .group_by(r.hour)
        .having(energy > plant.installed_mw + NOISE)
    )
    above = Counter(max(readings.bucket_start(hour, step), day_start(first)) for hour in hours)
    buckets = readings.total(session, ids, first, last, step)
    return [PlantBucket(bucket, above[bucket.start]) for bucket in buckets]
