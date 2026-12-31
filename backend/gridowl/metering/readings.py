# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The hourly readings store: versioned writes and aggregated reads."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from enum import StrEnum

from sqlalchemy import func, insert, select, update
from sqlalchemy.orm import Session

from gridowl.core.time import day_start, market_day_period, utc_now
from gridowl.metering.models import STAND_INS, Meter, MeterReading, Quality

_CHUNK = 500


@dataclass(frozen=True)
class HourValue:
    """A reading to store. `hour` is the UTC start of the hour."""

    hour: datetime
    consumption_mwh: float | None
    generation_mwh: float | None
    quality: Quality


@dataclass(frozen=True)
class StoreResult:
    new: int = 0  # hours without a reading until now
    changed: int = 0  # hours that got a newer version
    unchanged: int = 0
    kept: int = 0  # stand-ins refused because something better exists

    def __add__(self, other: "StoreResult") -> "StoreResult":
        return StoreResult(
            self.new + other.new,
            self.changed + other.changed,
            self.unchanged + other.unchanged,
            self.kept + other.kept,
        )


@dataclass(frozen=True)
class _Current:
    id: int
    version: int
    value: HourValue


def _current(
    session: Session, meter_id: int, hours: Sequence[datetime]
) -> dict[datetime, _Current]:
    r = MeterReading
    rows = session.execute(
        select(r.id, r.version, r.hour, r.consumption_mwh, r.generation_mwh, r.quality).where(
            r.meter_id == meter_id, r.current, r.hour >= min(hours), r.hour <= max(hours)
        )
    )
    return {
        hour: _Current(row_id, version, HourValue(hour, consumption, generation, quality))
        for row_id, version, hour, consumption, generation, quality in rows
    }


def compare(session: Session, meter_id: int, values: Iterable[HourValue]) -> StoreResult:
    """What `store` would do, without writing."""
    return _plan(session, meter_id, values)[0]


def _plan(
    session: Session, meter_id: int, values: Iterable[HourValue]
) -> tuple[StoreResult, list[tuple[HourValue, _Current | None]]]:
    by_hour = {value.hour: value for value in values}  # the last value of an hour wins
    if not by_hour:
        return StoreResult(), []
    known = _current(session, meter_id, list(by_hour))
    result = StoreResult()
    writes: list[tuple[HourValue, _Current | None]] = []
    for hour, value in sorted(by_hour.items()):
        old = known.get(hour)
        if old is None:
            result = replace(result, new=result.new + 1)
        elif old.value == value:
            result = replace(result, unchanged=result.unchanged + 1)
            continue
        elif value.quality.is_real and not old.value.quality.is_real:
            result = replace(result, new=result.new + 1)
        elif old.value.quality.rank > value.quality.rank:
            result = replace(result, kept=result.kept + 1)
            continue
        else:
            result = replace(result, changed=result.changed + 1)
        writes.append((value, old))
    return result, writes


def store(session: Session, meter: Meter, values: Iterable[HourValue], source: str) -> StoreResult:
    """Write readings into the caller's transaction.

    The same value again changes nothing. A newer value becomes the current version and the
    old one stays as history. A stand-in never replaces a real reading or a better stand-in.
    """
    result, writes = _plan(session, meter.id, values)
    _write(session, meter, writes, source)
    return result


def _write(
    session: Session, meter: Meter, writes: Sequence[tuple[HourValue, _Current | None]], source: str
) -> None:
    replaced = [old.id for _, old in writes if old]
    for i in range(0, len(replaced), _CHUNK):
        ids = replaced[i : i + _CHUNK]
        session.execute(
            update(MeterReading).where(MeterReading.id.in_(ids)).values(current=False),
            execution_options={"synchronize_session": False},
        )
    now = utc_now()
    if writes:
        session.execute(
            # RETURNING makes SQLAlchemy send many rows per statement: 4x faster on PostgreSQL
            insert(MeterReading).returning(MeterReading.id),
            [
                {
                    "meter_id": meter.id,
                    "hour": value.hour,
                    "version": old.version + 1 if old else 1,
                    "current": True,
                    "consumption_mwh": value.consumption_mwh,
                    "generation_mwh": value.generation_mwh,
                    "quality": value.quality,
                    "source": source,
                    "received_at": now,
                }
                for value, old in writes
            ],
        )


def take_back(session: Session, meter: Meter, quality: Quality, source: str) -> int:
    """Values of this quality turned out to be wrong: their hours are without one again."""
    r = MeterReading
    query = select(r.hour).where(r.meter_id == meter.id, r.current, r.quality == quality)
    hours = list(session.scalars(query))
    if hours:
        known = _current(session, meter.id, hours)
        wrong = [(HourValue(hour, None, None, Quality.MISSING), known[hour]) for hour in hours]
        _write(session, meter, wrong, source)
    return len(hours)


class Step(StrEnum):
    HOUR = "hour"
    DAY = "day"
    MONTH = "month"


@dataclass
class Bucket:
    """Sum over an hour, a market day or a month. Energies are None when no hour has a value."""

    start: datetime
    expected: int = 0  # meter hours in the bucket
    present: int = 0  # hours with any value, filled ones included
    estimated: int = 0
    filled: int = 0  # by any stand-in
    field: int = 0  # those of them that a gateway counted
    consumption_mwh: float | None = None
    generation_mwh: float | None = None

    @property
    def complete(self) -> bool:
        """Every hour has a real reading."""
        return self.present == self.expected and self.filled == 0


def bucket_start(hour: datetime, step: Step) -> datetime:
    if step is Step.HOUR:
        return hour
    day, _ = market_day_period(hour)
    return day_start(day if step is Step.DAY else day.replace(day=1))


def total(
    session: Session, meter_ids: Sequence[int], first: date, last: date, step: Step
) -> list[Bucket]:
    """Sum of the meters for the market days first..last, both included."""
    start, end = day_start(first), day_start(last + timedelta(days=1))
    buckets: dict[datetime, Bucket] = {}
    of_hour: dict[datetime, Bucket] = {}
    for i in range(int((end - start) / timedelta(hours=1))):
        hour = start + timedelta(hours=i)
        key = bucket_start(hour, step)
        bucket = buckets.setdefault(key, Bucket(start=max(key, start)))
        bucket.expected += len(meter_ids)
        of_hour[hour] = bucket
    r = MeterReading
    rows = session.execute(
        select(
            r.hour, r.quality, func.count(), func.sum(r.consumption_mwh), func.sum(r.generation_mwh)
        )
        .where(r.meter_id.in_(meter_ids), r.current, r.hour >= start, r.hour < end)
        .where(r.quality != Quality.MISSING)
        .group_by(r.hour, r.quality)
    )
    for hour, quality, count, consumption, generation in rows:
        bucket = of_hour[hour]
        bucket.present += count
        if quality is Quality.ESTIMATED:
            bucket.estimated += count
        elif quality in STAND_INS:
            bucket.filled += count
            bucket.field += count if quality is Quality.FIELD else 0
        if consumption is not None:
            bucket.consumption_mwh = (bucket.consumption_mwh or 0.0) + consumption
        if generation is not None:
            bucket.generation_mwh = (bucket.generation_mwh or 0.0) + generation
    return list(buckets.values())


def values(session: Session, meter_id: int, start: datetime, end: datetime) -> list[HourValue]:
    """Current values of one meter for start <= hour < end, in order; absent hours are left out."""
    r = MeterReading
    rows = session.execute(
        select(r.hour, r.consumption_mwh, r.generation_mwh, r.quality)
        .where(r.meter_id == meter_id, r.current, r.hour >= start, r.hour < end)
        .order_by(r.hour)
    )
    return [HourValue(*row) for row in rows]
