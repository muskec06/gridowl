# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Quarters and hours from the counters that arrived, and how they compare with OSOS."""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from gridowl.core.time import day_start, market_day_period
from gridowl.field import counters
from gridowl.field.counters import HOUR, QUARTER, Sample
from gridowl.field.models import (
    COUNTERS,
    Channel,
    CounterEvent,
    FieldQuarter,
    Quantity,
    RawValue,
)
from gridowl.metering import readings
from gridowl.metering.models import Direction, Meter, MeterReading, Quality
from gridowl.metering.readings import HourValue

SOURCE = "field"
DAY = timedelta(days=1)
LOOK_BACK = 60 * DAY  # for the highest hour of a meter
# Of a longer silence only the sum is known: the previous day tells more about its hours.
SPREAD_MINUTES = 180
APART_PERCENT = 2.0
ENOUGH_HOURS = 20  # of a day, before a difference is worth telling
_REAL = [quality for quality in Quality if quality.is_real]
_SIDE = {Direction.CONSUMPTION: Quantity.ENERGY_IN, Direction.GENERATION: Quantity.ENERGY_OUT}


def factor_at(channel: Channel, at: datetime) -> float:
    """The multiplier of the market day."""
    day = market_day_period(at)[0].isoformat()
    for old in channel.earlier_multipliers:  # in order of time
        if day < old["until"]:
            return float(old["value"])
    return channel.multiplier


def _most(session: Session, meter: Meter, before: datetime) -> float:
    r = MeterReading
    value = r.consumption_mwh if meter.kind is Direction.CONSUMPTION else r.generation_mwh
    query = select(func.max(value)).where(
        r.meter_id == meter.id,
        r.current,
        r.quality.in_(_REAL),
        r.hour >= before - LOOK_BACK,
        r.hour < before,
    )
    return (session.scalar(query) or 0.0) * 1000


def _samples(session: Session, channel: Channel, first: datetime, last: datetime) -> list[Sample]:
    """The readings from first to last, a day before them, and what follows until the quarter of
    the next one is over."""
    v = RawValue
    mine = select(v.at, v.value).where(v.channel_id == channel.id, v.timed)
    before = session.execute(mine.where(v.at < first).order_by(v.at.desc()).limit(2)).all()
    start = min([row.at for row in before] + [first - DAY])
    rows = list(session.execute(mine.where(v.at >= start, v.at <= last).order_by(v.at)))
    later = mine.where(v.at > last).order_by(v.at)
    if following := session.execute(later.limit(1)).first():
        rows += session.execute(later.where(v.at <= following.at + QUARTER)).all()
        rows += session.execute(later.where(v.at > following.at + QUARTER).limit(1)).all()
    return [Sample(at, value) for at, value in rows]


def _write_quarters(
    session: Session,
    meter: Meter,
    quantity: Quantity,
    found: list[counters.Quarter],
    start: datetime,
    end: datetime,
) -> None:
    q = FieldQuarter
    query = select(q).where(
        q.meter_id == meter.id, q.quantity == quantity, q.start >= start, q.start < end
    )
    there = {row.start: row for row in session.scalars(query)}
    for quarter in found:
        row = there.pop(quarter.start, None)
        if row is None:
            row = q(meter_id=meter.id, quantity=quantity, start=quarter.start)
            session.add(row)
        row.kwh = quarter.kwh
        row.estimated = quarter.estimated
        row.spread_minutes = quarter.spread_minutes
    for row in there.values():
        session.delete(row)
    session.flush()


def _hours(
    session: Session, meter: Meter, start: datetime, end: datetime
) -> dict[datetime, dict[Quantity, tuple[float, int]]]:
    """MWh of the hours whose four quarters are there, and the longest spread in them."""
    q = FieldQuarter
    query = select(q.quantity, q.start, q.kwh, q.spread_minutes).where(
        q.meter_id == meter.id,
        q.quantity.in_(_SIDE.values()),
        q.start >= start,
        q.start < end,
    )
    parts: defaultdict[tuple[datetime, Quantity], list[tuple[float, int]]] = defaultdict(list)
    for quantity, at, kwh, spread in session.execute(query):
        parts[counters.floor(at, HOUR), quantity].append((kwh, spread))
    found: dict[datetime, dict[Quantity, tuple[float, int]]] = {}
    for (hour, quantity), rows in parts.items():
        if len(rows) == HOUR // QUARTER:
            mwh = sum(kwh for kwh, _ in rows) / 1000
            found.setdefault(hour, {})[quantity] = (mwh, max(spread for _, spread in rows))
    return found


def _write_hours(session: Session, meter: Meter, start: datetime, end: datetime) -> None:
    """Hours for the readings table, where any reading of OSOS goes before them."""
    values: list[HourValue] = []
    for hour, sides in sorted(_hours(session, meter, start, end).items()):
        own = sides.get(_SIDE[meter.kind])
        if own is None or own[1] > SPREAD_MINUTES:
            continue
        taken, given = sides.get(Quantity.ENERGY_IN), sides.get(Quantity.ENERGY_OUT)
        values.append(
            HourValue(
                hour,
                round(taken[0], 6) if taken else None,
                round(given[0], 6) if given else None,
                Quality.FIELD,
            )
        )
    readings.store(session, meter, values, SOURCE)


def refresh(session: Session, channel: Channel, first: datetime, last: datetime) -> None:
    """Make the energy anew around readings that arrived. The caller commits."""
    quantity = channel.quantity
    if quantity is None or quantity not in COUNTERS or channel.meter_id is None:
        return
    samples = _samples(session, channel, first, last)
    if len(samples) < 2:
        return
    meter = session.get_one(Meter, channel.meter_id)
    energy = quantity in _SIDE.values()
    most = _most(session, meter, first) if energy else 0.0
    found, events = counters.stretches(samples, lambda at: factor_at(channel, at), most)

    # what the new readings touch: from the reading before the first to the one after the last
    start = max((s.at for s in samples if s.at < first), default=samples[0].at)
    end = min((s.at for s in samples if s.at > last), default=samples[-1].at)
    start, end = counters.floor(start), counters.floor(end) + QUARTER
    made = [quarter for quarter in counters.quarters(found) if start <= quarter.start < end]
    _write_quarters(session, meter, quantity, made, start, end)

    e = CounterEvent
    session.execute(delete(e).where(e.channel_id == channel.id, e.at >= start, e.at < end))
    session.add_all(
        e(channel_id=channel.id, at=x.at, kind=x.kind, before=x.before, after=x.after)
        for x in events
        if start <= x.at < end
    )
    session.flush()
    if energy:
        _write_hours(session, meter, counters.floor(start, HOUR), end + HOUR)


def refresh_all(session: Session, channel: Channel) -> None:
    v = RawValue
    span = select(func.min(v.at), func.max(v.at)).where(v.channel_id == channel.id, v.timed)
    first, last = session.execute(span).one()
    if first:
        refresh(session, channel, first, last)


def take_back(session: Session, meter_id: int, quantity: Quantity) -> None:
    """The channel meant something else: nothing made of it stays in use."""
    q = FieldQuarter
    session.execute(delete(q).where(q.meter_id == meter_id, q.quantity == quantity))
    if quantity in _SIDE.values():
        readings.take_back(session, session.get_one(Meter, meter_id), Quality.FIELD, SOURCE)


@dataclass(frozen=True)
class DayPair:
    """A market day by the gateway and by OSOS, over the hours that both have."""

    meter_id: int
    day: date
    hours: int
    field_mwh: float
    osos_mwh: float

    @property
    def percent(self) -> float | None:
        """Of OSOS; above zero: the gateway counted more."""
        if not self.osos_mwh:
            return None
        return round((self.field_mwh / self.osos_mwh - 1) * 100, 2) + 0.0  # never minus zero

    @property
    def apart(self) -> bool:
        if self.hours < ENOUGH_HOURS:
            return False
        if self.percent is None:
            return self.field_mwh > 0
        return abs(self.percent) > APART_PERCENT


def compare(session: Session, meters: Sequence[Meter], first: date, last: date) -> list[DayPair]:
    start, end = day_start(first), day_start(last + DAY)
    found: list[DayPair] = []
    for meter in meters:
        ours = _hours(session, meter, start, end)
        if not ours:
            continue
        sums: defaultdict[date, list[tuple[float, float]]] = defaultdict(list)
        for row in readings.values(session, meter.id, start, end):
            side = ours.get(row.hour, {}).get(_SIDE[meter.kind])
            consumes = meter.kind is Direction.CONSUMPTION
            real = row.consumption_mwh if consumes else row.generation_mwh
            if side and real is not None and row.quality.is_real:
                sums[market_day_period(row.hour)[0]].append((side[0], real))
        found += [
            DayPair(meter.id, day, len(rows), sum(a for a, _ in rows), sum(b for _, b in rows))
            for day, rows in sorted(sums.items())
        ]
    return found


def measured(session: Session, organization_id: int) -> list[Meter]:
    """The meters whose energy a gateway counts."""
    c = Channel
    ids = select(c.meter_id).where(
        c.organization_id == organization_id, c.quantity.in_(_SIDE.values())
    )
    return list(session.scalars(select(Meter).where(Meter.id.in_(ids)).order_by(Meter.name)))


def apart(session: Session, organization_id: int, day: date) -> list[tuple[Meter, DayPair]]:
    """Where the gateway and OSOS do not agree about the day."""
    meters = measured(session, organization_id)
    names = {meter.id: meter for meter in meters}
    return [
        (names[pair.meter_id], pair) for pair in compare(session, meters, day, day) if pair.apart
    ]
