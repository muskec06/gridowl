# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn, SimClock
from gridowl.connectors.models import ConnectorAccount
from gridowl.core.models import Organization, Role
from gridowl.core.time import day_start
from gridowl.metering import readings
from gridowl.metering.gaps import DayRate, Gaps, MeterStatus, fill_gaps, reading_rate, status
from gridowl.metering.models import Meter, MeterReading, Quality
from gridowl.metering.readings import HourValue
from gridowl.metering.service import sync_meter
from gridowl.metering.tests.test_readings import day_values, make_meter
from gridowl.settings import Settings
from sim.demo.consumption import arrival_delay
from sim.demo.seed import seed_master_data

DAY = date(2026, 3, 2)


def later(days: int) -> date:
    return DAY + timedelta(days=days)


@pytest.fixture
def meter(session: Session, organization: Organization) -> Meter:
    """Has one real day, DAY, with 2 MWh in each hour."""
    row = make_meter(session, organization)
    readings.store(session, row, day_values(DAY, 2.0), "excel")
    return row


def current(session: Session, meter: Meter, day: date) -> list[HourValue]:
    return readings.values(session, meter.id, day_start(day), day_start(day + timedelta(days=1)))


def test_only_hours_that_are_due_are_filled(session: Session, meter: Meter) -> None:
    now = day_start(later(1)) + timedelta(hours=9, minutes=30)
    assert fill_gaps(session, meter, DAY, later(1), now) == Gaps(filled=6)  # 9:30 less 3 h
    rows = current(session, meter, later(1))
    assert {(r.consumption_mwh, r.quality) for r in rows} == {(2.0, Quality.FILLED)}
    assert len(current(session, meter, DAY)) == 24
    meter.arrival_hours = 0
    assert fill_gaps(session, meter, DAY, later(1), now) == Gaps(filled=9)


def test_a_reading_replaces_its_fill_and_the_fills_after_it(session: Session, meter: Meter) -> None:
    now = day_start(later(4))
    assert fill_gaps(session, meter, DAY, later(3), now) == Gaps(filled=69)
    # the first late day arrives: the two days after it now follow it, not the older day
    result = readings.store(session, meter, day_values(later(1), 3.0), "excel")
    assert (result.new, result.changed) == (24, 0)
    assert fill_gaps(session, meter, DAY, later(3), now) == Gaps(filled=45)
    assert {(r.consumption_mwh, r.quality) for r in current(session, meter, later(1))} == {
        (3.0, Quality.MEASURED)
    }
    for day in (later(2), later(3)):
        assert {r.consumption_mwh for r in current(session, meter, day)} == {3.0}
    versions = session.scalars(
        select(MeterReading).where(MeterReading.hour == day_start(later(1)))
    ).all()
    assert [(v.version, v.quality, v.source) for v in versions] == [
        (1, Quality.FILLED, "fill"),
        (2, Quality.MEASURED, "excel"),
    ]


def test_after_seven_days_the_hours_are_missing(session: Session, meter: Meter) -> None:
    now = day_start(later(10))
    assert fill_gaps(session, meter, DAY, later(8), now) == Gaps(filled=7 * 24, missing=24)
    assert {(r.consumption_mwh, r.quality) for r in current(session, meter, later(8))} == {
        (None, Quality.MISSING)
    }
    [total] = readings.total(session, [meter.id], later(8), later(8), readings.Step.DAY)
    assert (total.present, total.consumption_mwh) == (0, None)


def test_nothing_before_the_first_reading(session: Session, organization: Organization) -> None:
    meter = make_meter(session, organization)
    now = day_start(later(1)) + timedelta(hours=12)
    assert fill_gaps(session, meter, DAY, DAY, now) == Gaps()
    readings.store(session, meter, day_values(DAY, 1.0)[10:20], "excel")
    # the first day has no day before it: its open end is missing, its start was never there
    assert fill_gaps(session, meter, DAY, DAY, now) == Gaps(missing=4)
    assert len(current(session, meter, DAY)) == 14


def test_status(session: Session, organization: Organization, meter: Meter) -> None:
    silent = make_meter(session, organization, 2)
    last, awaited = day_start(DAY) + timedelta(hours=23), day_start(later(1))

    def of(now: datetime) -> list[MeterStatus]:
        fill_gaps(session, meter, DAY, later(1), now)  # fills do not count as readings
        return status(session, [meter, silent], now)

    unknown = MeterStatus(silent.id, None, True, None)
    assert of(awaited + timedelta(hours=3, minutes=59)) == [
        MeterStatus(meter.id, last, False, None),
        unknown,
    ]
    assert of(awaited + timedelta(hours=4)) == [
        MeterStatus(meter.id, last, True, awaited),
        unknown,
    ]


def test_reading_rate(session: Session, organization: Organization, meter: Meter) -> None:
    silent = make_meter(session, organization, 2)
    now = day_start(later(1)) + timedelta(hours=9)
    fill_gaps(session, meter, DAY, later(1), now)
    rates = reading_rate(session, [meter, silent], DAY, later(2), now)
    assert [rate.days for rate in rates] == [
        [DayRate(DAY, 24, 24), DayRate(later(1), 6, 0), DayRate(later(2), 0, 0)],
        [DayRate(DAY, 24, 0), DayRate(later(1), 6, 0), DayRate(later(2), 0, 0)],
    ]


def test_status_api(client: TestClient, session: Session, sign_in: SignIn) -> None:
    user = sign_in(Role.VIEWER)
    meter = make_meter(session, user.organization)
    make_meter(session, user.organization, 2).active = False
    session.commit()
    assert client.get("/api/meters/status").json() == [
        {"meter_id": meter.id, "last_hour": None, "late": True, "since": None}
    ]
    assert client.get("/api/readings/rate?from=2026-03-02&to=2026-03-02").json() == [
        {"meter_id": meter.id, "days": [{"day": "2026-03-02", "due": 24, "arrived": 0}]}
    ]


def test_late_day_of_the_demo_portal(
    session: Session, sign_in: SignIn, settings: Settings, sim_http: TestClient, sim_clock: SimClock
) -> None:
    """Sync, fill, and the replacement when the late day arrives."""
    user = sign_in()
    seed_master_data(session, user, settings)
    meter = session.scalars(select(Meter).where(Meter.external_id == "90000003")).one()
    account = select(ConnectorAccount.id).where(ConnectorAccount.name == "Demo Portal B")
    meter.connector_account_id = session.scalar(account)
    days = (date(2026, 4, 1) + timedelta(days=n) for n in range(365))
    late = next(d for d in days if arrival_delay(meter.external_id, d) > timedelta(hours=20))
    first = late - timedelta(days=2)

    sim_clock.now = now = day_start(late) + timedelta(hours=16)
    sync_meter(session, meter, first, late, settings)
    assert fill_gaps(session, meter, first, late, now) == Gaps(filled=13)
    stand_in = current(session, meter, late)
    assert [r.consumption_mwh for r in stand_in] == [
        r.consumption_mwh for r in current(session, meter, late - timedelta(days=1))[:13]
    ]

    sim_clock.now = now = day_start(late) + timedelta(days=4)
    assert sync_meter(session, meter, late, late, settings).new == 24
    assert fill_gaps(session, meter, late, late, now) == Gaps()
    assert all(r.quality.is_real for r in current(session, meter, late))
