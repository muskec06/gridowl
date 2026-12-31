# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""From what the simulated site sends to hours that stand in for OSOS."""

from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.core.models import Role, User
from gridowl.core.time import day_start, market_day_period, utc_now
from gridowl.field import energy, intake, service
from gridowl.field.counters import EventKind
from gridowl.field.models import Channel, CounterEvent, FieldQuarter, Quantity
from gridowl.field.models import Gateway as Device
from gridowl.metering import readings
from gridowl.metering.gaps import fill_gaps
from gridowl.metering.models import Direction, Meter, Quality, ReadingSource, Site
from gridowl.metering.readings import HourValue, Step
from gridowl.notify import events
from sim.demo import consumption
from sim.field.site import Analyser, Gateway

QUARTER, HOUR = timedelta(minutes=15), timedelta(hours=1)
SOURCE = "90000001"
TODAY = market_day_period(utc_now())[0]
DAY = TODAY - timedelta(days=1)
START = day_start(DAY)
NOW = day_start(TODAY)


class Bench:
    """A meter, and a simulated site whose first analyser counts what it measures."""

    def __init__(self, session: Session, user: User) -> None:
        self.session, self.user = session, user
        own: dict[str, Any] = {"organization_id": user.organization_id}
        site = Site(name="A", latitude=39, longitude=32, **own)
        self.meter = Meter(
            name="M", external_id="M", kind=Direction.CONSUMPTION, source=ReadingSource.EXCEL, **own
        )
        session.add_all([site, self.meter])
        session.flush()
        self.device = Device(name="Box", site_id=site.id, **own)
        self.channel = Channel(tag="m1.kwh", **own)
        self.device.channels.append(self.channel)
        session.add(self.device)
        session.commit()
        self.analyser = Analyser(SOURCE, START - 2 * HOUR)
        self.gateway = Gateway({"m1": self.analyser}, self._post)

    def _post(self, batch: dict[str, Any]) -> int:
        data = intake.Batch.model_validate(batch)
        intake.take(
            self.session, self.device, data, NOW + timedelta(minutes=10), timedelta(days=90)
        )
        self.session.commit()
        return 200

    def name(self, **data: Any) -> None:
        given: dict[str, Any] = {"quantity": Quantity.ENERGY_IN, "meter_id": self.meter.id} | data
        service.name_channel(self.session, self.channel.id, service.ChannelIn(**given), self.user)

    def run(self, first: datetime, last: datetime, every: timedelta = QUARTER) -> None:
        at = first
        while at <= last:
            self.gateway.read(at)
            at += every
        self.gateway.send(NOW + timedelta(minutes=10))

    def osos(self, scale: float = 1.0, first: datetime = START, hours: int = 24) -> None:
        truth = _truth()
        values = [
            HourValue(first + n * HOUR, truth[first + n * HOUR] * scale, None, Quality.MEASURED)
            for n in range(hours)
        ]
        readings.store(self.session, self.meter, values, "excel")
        self.session.commit()

    def hours(self) -> dict[datetime, HourValue]:
        rows = readings.values(self.session, self.meter.id, START, NOW)
        return {row.hour: row for row in rows}

    def events(self) -> list[EventKind]:
        return list(self.session.scalars(select(CounterEvent.kind).order_by(CounterEvent.at)))


def _truth() -> dict[datetime, float]:
    frame = consumption.consumption(SOURCE, START - 24 * HOUR, NOW)
    stamps = (stamp.to_pydatetime() for stamp in frame.index)
    return dict(zip(stamps, (frame["consumption_kwh"] / 1000).tolist(), strict=True))


@pytest.fixture
def bench(session: Session, sign_in: Callable[..., User]) -> Bench:
    return Bench(session, sign_in(Role.ADMIN))


def _right(bench: Bench, tolerance: float = 0.0001) -> None:
    truth = _truth()
    hours = bench.hours()
    assert len(hours) == 24
    for hour, row in hours.items():
        assert row.consumption_mwh == pytest.approx(truth[hour], abs=tolerance), hour


def test_a_day_of_counters_is_a_day_of_hours(bench: Bench) -> None:
    bench.name()
    bench.run(START - HOUR, NOW)
    _right(bench)
    assert {row.quality for row in bench.hours().values()} == {Quality.FIELD}
    [bucket] = readings.total(bench.session, [bench.meter.id], DAY, DAY, Step.DAY)
    assert (bucket.present, bucket.filled, bucket.field, bucket.complete) == (24, 24, 24, False)


@pytest.mark.parametrize(
    "fault", ["in pieces", "twice", "newest first", "named later", "odd minutes"]
)
def test_the_way_of_arrival_changes_nothing(bench: Bench, fault: str) -> None:
    if fault != "named later":
        bench.name()
    bench.gateway.twice = fault == "twice"
    bench.gateway.newest_first = fault == "newest first"
    if fault == "in pieces":
        for n in range(25):
            first = START + (n - 1) * HOUR
            bench.run(first + QUARTER, first + HOUR)
    elif fault == "odd minutes":
        bench.run(START - timedelta(minutes=7), NOW + timedelta(minutes=8), timedelta(minutes=5))
    else:
        bench.run(START - HOUR, NOW, timedelta(minutes=5))
    if fault == "named later":
        assert bench.hours() == {}
        bench.name()
    _right(bench, tolerance=0.05 if fault == "odd minutes" else 0.0001)


def test_an_outage_is_bridged_by_its_sum(bench: Bench) -> None:
    bench.name()
    bench.run(START, START + 6 * HOUR)
    bench.run(START + 8 * HOUR, START + 14 * HOUR)  # two hours silent
    bench.run(START + 20 * HOUR, NOW)  # six: too long to say which hour had what
    truth, hours = _truth(), bench.hours()
    assert set(hours) == {START + n * HOUR for n in range(24) if not 14 <= n < 20}
    silent = [START + n * HOUR for n in (6, 7)]
    assert sum(hours[h].consumption_mwh or 0 for h in silent) == pytest.approx(
        sum(truth[h] for h in silent), abs=0.0001
    )
    q = FieldQuarter
    kwh = list(bench.session.scalars(select(q.kwh).where(q.start >= START, q.start < NOW)))
    assert len(kwh) == 96
    assert sum(kwh) / 1000 == pytest.approx(sum(truth[h] for h in truth if h >= START), abs=0.001)
    # and when the kept readings arrive, the hours are the measured ones
    bench.run(START + 6 * HOUR, START + 8 * HOUR)
    bench.run(START + 14 * HOUR, START + 20 * HOUR)
    _right(bench)


def test_a_reset_and_another_meter(bench: Bench) -> None:
    bench.osos(first=START - 24 * HOUR)  # says how much an hour can be
    bench.name()
    bench.analyser.resets = [START + 5 * HOUR + timedelta(minutes=10)]
    bench.analyser.replaced = {START + 9 * HOUR + timedelta(minutes=5): 990_000.0}
    bench.run(START - HOUR, NOW)
    assert bench.events() == [EventKind.RESET, EventKind.REPLACED]
    _right(bench, tolerance=0.2)  # one quarter of these two hours has the power beside it
    q = FieldQuarter
    assert len(list(bench.session.scalars(select(q.start).where(q.estimated)))) == 2


def test_osos_goes_before_and_the_day_before_after(bench: Bench) -> None:
    bench.osos(first=START - 24 * HOUR)
    bench.meter.arrival_hours = 1
    fill_gaps(bench.session, bench.meter, DAY, DAY, NOW + HOUR)
    assert {row.quality for row in bench.hours().values()} == {Quality.FILLED}
    bench.name()
    bench.run(START - HOUR, NOW)
    _right(bench)
    again = fill_gaps(bench.session, bench.meter, DAY, DAY, NOW + HOUR)
    assert (again.filled, again.missing) == (0, 0)
    assert {row.quality for row in bench.hours().values()} == {Quality.FIELD}
    bench.osos(scale=0.5)
    assert {row.quality for row in bench.hours().values()} == {Quality.MEASURED}
    bench.run(START - HOUR, NOW, timedelta(minutes=5))
    assert {row.quality for row in bench.hours().values()} == {Quality.MEASURED}


def test_the_comparison_finds_a_wrong_multiplier(bench: Bench) -> None:
    bench.osos()
    bench.name(multiplier=40)
    bench.run(START - HOUR, NOW)

    def told() -> list[dict[str, Any]]:
        found = events.current(bench.session, bench.user.organization_id, NOW + 2 * HOUR)
        return [event.data for event in found if event.kind == "field_differs"]

    [pair] = energy.compare(bench.session, [bench.meter], DAY, DAY)
    assert (pair.hours, pair.apart) == (24, True)
    assert pair.percent == pytest.approx(3900, abs=1)
    assert told() == [{"unit": "M", "day": DAY.isoformat()}]
    bench.name(multiplier=1)
    [pair] = energy.compare(bench.session, [bench.meter], DAY, DAY)
    assert (pair.percent, pair.apart) == (pytest.approx(0, abs=0.01), False)
    assert told() == []


def test_new_transformers_from_a_day_on(bench: Bench) -> None:
    bench.name()
    bench.run(START - 2 * HOUR, NOW)
    bench.name(multiplier=2, multiplier_from=DAY)
    truth = _truth()
    rows = readings.values(bench.session, bench.meter.id, START - 2 * HOUR, NOW)
    assert rows[0].consumption_mwh == pytest.approx(truth[START - 2 * HOUR], abs=0.0001)
    assert rows[2].consumption_mwh == pytest.approx(2 * truth[START], abs=0.0002)
    bench.name(multiplier=3, multiplier_from=date(2030, 1, 1))
    assert bench.channel.earlier_multipliers == [
        {"until": DAY.isoformat(), "value": 1.0},
        {"until": "2030-01-01", "value": 2.0},
    ]
    bench.name(multiplier=5)  # it was always that
    assert bench.channel.earlier_multipliers == []


def test_a_channel_that_meant_something_else(bench: Bench) -> None:
    bench.name()
    bench.run(START - HOUR, NOW)
    bench.name(quantity=None, meter_id=None)
    assert {row.quality for row in bench.hours().values()} == {Quality.MISSING}
    assert list(bench.session.scalars(select(FieldQuarter))) == []
