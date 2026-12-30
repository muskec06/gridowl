# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Late readings: who is late, and the stand-in values until they arrive (D-010, D-032)."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gridowl.core.time import day_start, to_utc
from gridowl.metering import readings
from gridowl.metering.models import Meter, MeterReading, Quality
from gridowl.metering.readings import HourValue

SOURCE = "fill"
DAYS_BACK = 7  # how old the day may be that stands in
HOUR = timedelta(hours=1)
DAY = timedelta(days=1)
_REAL = [quality for quality in Quality if quality.is_real]


def due_until(meter: Meter, now: datetime) -> datetime:
    """Readings of the hours before this one should have arrived."""
    edge = to_utc(now) - timedelta(hours=meter.arrival_hours)
    return edge.replace(minute=0, second=0, microsecond=0)


@dataclass(frozen=True)
class Gaps:
    """Hours of the range without a reading, by what stands in for them."""

    filled: int = 0
    missing: int = 0


def fill_gaps(session: Session, meter: Meter, first: date, last: date, now: datetime) -> Gaps:
    """Give every hour of the market days first..last that is due and has no reading the value
    of the same hour on the latest day with a reading, at most seven days back.

    Hours before the meter's first reading are left alone. Runs in the caller's transaction and
    can be repeated: a day that has arrived since then improves the fills after it.
    """
    r = MeterReading
    begin = session.scalar(
        select(func.min(r.hour)).where(r.meter_id == meter.id, r.current, r.quality.in_(_REAL))
    )
    if begin is None:
        return Gaps()
    start = max(day_start(first), begin)
    end = min(day_start(last + DAY), due_until(meter, now))
    if start >= end:
        return Gaps()
    known = readings.values(session, meter.id, start - DAYS_BACK * DAY, end)
    real = {value.hour: value for value in known if value.quality.is_real}
    fills: list[HourValue] = []
    hour = start
    while hour < end:
        if hour not in real:
            earlier = (real.get(hour - days * DAY) for days in range(1, DAYS_BACK + 1))
            source = next((value for value in earlier if value), None)
            fills.append(
                HourValue(hour, source.consumption_mwh, source.generation_mwh, Quality.FILLED)
                if source
                else HourValue(hour, None, None, Quality.MISSING)
            )
        hour += HOUR
    readings.store(session, meter, fills, SOURCE)
    filled = sum(value.quality is Quality.FILLED for value in fills)
    return Gaps(filled, len(fills) - filled)


@dataclass(frozen=True)
class MeterStatus:
    meter_id: int
    last_hour: datetime | None  # start of the newest hour with a reading
    late: bool
    since: datetime | None  # first hour that is awaited; None: nothing ever arrived


def status(session: Session, meters: Sequence[Meter], now: datetime) -> list[MeterStatus]:
    """Newest reading of each meter, and whether the next one is overdue."""
    r = MeterReading
    rows = session.execute(
        select(r.meter_id, func.max(r.hour))
        .where(r.meter_id.in_([m.id for m in meters]), r.current, r.quality.in_(_REAL))
        .group_by(r.meter_id)
    )
    newest = {row[0]: row[1] for row in rows}
    result: list[MeterStatus] = []
    for meter in meters:
        hour = newest.get(meter.id)
        awaited = hour + HOUR if hour else None
        late = awaited is None or awaited < due_until(meter, now)
        result.append(MeterStatus(meter.id, hour, late, awaited if late else None))
    return result
