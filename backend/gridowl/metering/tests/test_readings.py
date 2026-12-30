# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.core.models import Organization, OrganizationKind, Role
from gridowl.core.time import day_hours, day_start
from gridowl.metering import readings
from gridowl.metering.models import Direction, Meter, MeterReading, Quality, ReadingSource
from gridowl.metering.readings import HourValue, Step, StoreResult

DAY = date(2026, 3, 1)


def make_meter(session: Session, organization: Organization, number: int = 1) -> Meter:
    meter = Meter(
        organization_id=organization.id,
        name=f"Meter {number}",
        external_id=str(number),
        kind=Direction.CONSUMPTION,
        source=ReadingSource.EXCEL,
    )
    session.add(meter)
    session.commit()
    return meter


def day_values(day: date, mwh: float, quality: Quality = Quality.MEASURED) -> list[HourValue]:
    return [HourValue(hour, mwh, 0.0, quality) for hour in day_hours(day)]


@pytest.fixture
def meter(session: Session, organization: Organization) -> Meter:
    return make_meter(session, organization)


def test_storing_twice_changes_nothing(session: Session, meter: Meter) -> None:
    rows = day_values(DAY, 1.5)
    assert readings.compare(session, meter.id, rows) == StoreResult(new=24)
    assert readings.store(session, meter, rows, "excel") == StoreResult(new=24)
    assert readings.store(session, meter, rows, "excel") == StoreResult(unchanged=24)
    assert readings.store(session, meter, [], "excel") == StoreResult()


@pytest.mark.parametrize(
    ("old", "new", "replaced"),
    [
        (Quality.FILLED, Quality.MEASURED, True),
        (Quality.FILLED, Quality.ESTIMATED, True),
        (Quality.MISSING, Quality.FILLED, True),
        (Quality.ESTIMATED, Quality.MEASURED, True),
        (Quality.MEASURED, Quality.MEASURED, True),
        (Quality.MEASURED, Quality.FILLED, False),
        (Quality.ESTIMATED, Quality.MISSING, False),
    ],
)
def test_replace_rules(
    session: Session, meter: Meter, old: Quality, new: Quality, replaced: bool
) -> None:
    hour = day_start(DAY)
    readings.store(session, meter, [HourValue(hour, 1.0, 0.0, old)], "a")
    result = readings.store(session, meter, [HourValue(hour, 2.0, 0.0, new)], "b")
    arrived = new.is_real and not old.is_real
    written = StoreResult(new=1) if arrived else StoreResult(changed=1)
    assert result == (written if replaced else StoreResult(kept=1))
    rows = session.scalars(select(MeterReading).order_by(MeterReading.version)).all()
    assert [(r.version, r.current, r.consumption_mwh) for r in rows] == (
        [(1, False, 1.0), (2, True, 2.0)] if replaced else [(1, True, 1.0)]
    )


def test_day_total_counts_local_days_and_gaps(
    session: Session, organization: Organization, meter: Meter
) -> None:
    second = make_meter(session, organization, 2)
    readings.store(session, meter, day_values(DAY, 1.0), "excel")
    partly = day_values(DAY, 2.0)[:20]
    partly += [HourValue(h, 2.0, 0.0, Quality.FILLED) for h in day_hours(DAY)[20:22]]
    readings.store(session, second, partly, "excel")
    # the hour before local midnight belongs to the day before
    before = day_start(DAY) - timedelta(hours=1)
    readings.store(session, meter, [HourValue(before, 100.0, 0.0, Quality.MEASURED)], "excel")
    [day] = readings.total(session, [meter.id, second.id], DAY, DAY, Step.DAY)
    assert day.start == datetime(2026, 2, 28, 21, tzinfo=UTC)
    assert day.consumption_mwh == pytest.approx(24 * 1.0 + 22 * 2.0)
    assert (day.expected, day.present, day.filled, day.complete) == (48, 46, 2, False)


def test_months_split_at_local_midnight(session: Session, meter: Meter) -> None:
    for day in (date(2026, 1, 31), date(2026, 2, 1)):
        readings.store(session, meter, day_values(day, 1.0), "excel")
    january, february = readings.total(
        session, [meter.id], date(2026, 1, 1), date(2026, 2, 28), Step.MONTH
    )
    assert (january.consumption_mwh, january.expected) == (24.0, 31 * 24)
    assert (february.consumption_mwh, february.expected) == (24.0, 28 * 24)


def test_hour_without_reading_has_no_value(session: Session, meter: Meter) -> None:
    readings.store(session, meter, [HourValue(day_start(DAY), None, None, Quality.MISSING)], "fill")
    hours = readings.total(session, [meter.id], DAY, DAY, Step.HOUR)
    assert len(hours) == 24
    assert (hours[0].consumption_mwh, hours[0].present) == (None, 0)


def test_api_is_limited_to_the_organization(
    client: TestClient, session: Session, meter: Meter, sign_in: SignIn
) -> None:
    other = Organization(name="Other", kind=OrganizationKind.SUPPLIER)
    session.add(other)
    session.commit()
    foreign = make_meter(session, other)
    for m in (meter, foreign):
        readings.store(session, m, day_values(DAY, 1.0), "excel")
    session.commit()
    sign_in(Role.VIEWER)
    query = {"from": "2026-03-01", "to": "2026-03-01"}
    assert client.get(f"/api/meters/{foreign.id}/readings", params=query).status_code == 404
    assert len(client.get(f"/api/meters/{meter.id}/readings", params=query).json()) == 24
    [day] = client.get("/api/readings/total", params=query | {"step": "day"}).json()
    assert day["consumption_mwh"] == 24
    assert day["complete"]
    assert day["start"] == "2026-02-28T21:00:00Z"


@pytest.mark.parametrize(
    ("last", "code"), [("2026-02-01", "invalid_period"), ("2029-01-01", "range_too_long")]
)
def test_bad_ranges(
    client: TestClient, meter: Meter, sign_in: SignIn, last: str, code: str
) -> None:
    sign_in()
    query = {"from": "2026-03-01", "to": last}
    response = client.get(f"/api/meters/{meter.id}/readings", params=query)
    assert response.json()["code"] == code
