# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.core.models import Role
from gridowl.core.time import day_hours, day_start
from gridowl.metering import api, readings
from gridowl.metering.models import Meter, Plant, Quality
from gridowl.metering.readings import HourValue
from gridowl.settings import Settings
from sim.demo.seed import seed_master_data

TODAY = date(2026, 3, 10)
DAY = timedelta(days=1)


@pytest.fixture
def plant(
    session: Session, sign_in: SignIn, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> Plant:
    def now() -> datetime:
        return day_start(TODAY) + timedelta(hours=9)

    monkeypatch.setattr(api, "utc_now", now)
    seed_master_data(session, sign_in(Role.OPERATOR), settings)
    row = session.scalars(select(Plant).where(Plant.name == "Demo River Plant")).one()
    row.installed_mw = 5
    session.commit()
    return row


def _store(
    session: Session,
    meter: Meter,
    day: date,
    mwh: float,
    hours: int = 24,
    quality: Quality = Quality.MEASURED,
) -> None:
    values = [HourValue(hour, 0.0, mwh, quality) for hour in day_hours(day)[:hours]]
    readings.store(session, meter, values, "aril")
    session.commit()


def _meter(session: Session, plant: Plant) -> Meter:
    return session.get_one(Meter, plant.meter_id)


def _card(client: TestClient, plant: Plant) -> dict[str, object]:
    rows = client.get("/api/plants/status").json()
    return next(row for row in rows if row["plant_id"] == plant.id)


def test_the_card_is_the_sum_of_the_readings(
    client: TestClient, session: Session, plant: Plant
) -> None:
    empty = _card(client, plant)
    assert (empty["metered"], empty["late"], empty["last_hour"]) == (True, True, None)
    assert empty["today_mwh"] is None

    meter = _meter(session, plant)
    for n in range(1, 31):
        _store(session, meter, TODAY - n * DAY, 1.0)
        _store(session, meter, TODAY - n * DAY - timedelta(days=365), 2.0)
    _store(session, meter, TODAY, 3.0, hours=7)
    card = _card(client, plant)
    assert (card["last_mwh"], card["late"]) == (3.0, False)
    assert str(card["last_hour"]).startswith("2026-03-10T03:00")  # 06:00 local
    assert card["today_mwh"] == pytest.approx(7 * 3.0)
    assert card["month_mwh"] == pytest.approx(7 * 3.0 + 9 * 24 * 1.0)
    assert card["stand_ins"] is False
    # the day that is not over does not count
    assert card["factor"] == pytest.approx(1 / 5)
    assert card["year_ago"] == pytest.approx(2 / 5)

    # the meter's own page says the same
    params = {"from": "2026-03-01", "to": "2026-03-10", "step": "month"}
    [month] = client.get(f"/api/meters/{meter.id}/readings", params=params).json()
    assert month["generation_mwh"] == card["month_mwh"]


def test_too_few_days_say_nothing_about_normal(
    client: TestClient, session: Session, plant: Plant
) -> None:
    for n in range(1, 27):
        _store(session, _meter(session, plant), TODAY - n * DAY, 1.0, quality=Quality.FILLED)
    assert _card(client, plant)["factor"] is None
    _store(session, _meter(session, plant), TODAY - 27 * DAY, 1.0)
    card = _card(client, plant)
    assert card["factor"] == pytest.approx(1 / 5)
    assert (card["year_ago"], card["stand_ins"]) == (None, True)


def test_energy_above_the_installed_power(
    client: TestClient, session: Session, plant: Plant
) -> None:
    meter = _meter(session, plant)
    _store(session, meter, TODAY - DAY, 5.0)  # exactly full is fine
    _store(session, meter, TODAY - 2 * DAY, 5.2, hours=3)

    def above(step: str, first: date = TODAY - 2 * DAY) -> list[int]:
        params = {"from": str(first), "to": str(TODAY), "step": step}
        answer = client.get(f"/api/plants/{plant.id}/readings", params=params).json()
        return [row["above"] for row in answer]

    assert above("hour") == [1] * 3 + [0] * 69
    assert above("day") == [3, 0, 0]
    assert above("month") == [3]  # the month begins inside the range
    assert above("day", TODAY - DAY) == [0, 0]


def test_whose_energy_it_is(client: TestClient, session: Session, plant: Plant) -> None:
    meter = _meter(session, plant)
    _store(session, meter, TODAY, 1.0, hours=2)
    plant.meter_id = None
    session.commit()
    assert _card(client, plant)["today_mwh"] == 2.0  # the unit has no other plant
    other = session.scalars(select(Plant).where(Plant.id != plant.id)).first()
    assert other is not None
    other.settlement_unit_id = plant.settlement_unit_id
    session.commit()
    card = _card(client, plant)
    assert (card["metered"], card["today_mwh"]) == (False, None)
    params = {"from": str(TODAY), "to": str(TODAY)}
    assert client.get(f"/api/plants/{plant.id}/readings", params=params).json() == []
    assert client.get("/api/plants/999/readings", params=params).status_code == 404
