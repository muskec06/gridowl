# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import date, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.core.models import AuditLog, Role
from gridowl.core.time import MARKET_TZ
from gridowl.generation.service import availability
from gridowl.metering.models import LicenseType, Plant, Technology

DAY = date(2026, 3, 10)


def at(hour: int, minute: int = 0, day: date = DAY) -> str:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=MARKET_TZ).isoformat()


@pytest.fixture
def plant(session: Session, sign_in: SignIn) -> Plant:
    user = sign_in(Role.OPERATOR)
    row = Plant(
        organization_id=user.organization_id,
        name="Mill",
        technology=Technology.HYDRO,
        license_type=LicenseType.LICENSED,
        installed_mw=6.0,
        schedule_notification=True,
    )
    session.add(row)
    session.commit()
    return row


def _outage(client: TestClient, plant: Plant, **values: Any) -> dict[str, Any]:
    body = {"plant_id": plant.id, "reason": "maintenance", **values}
    answer = client.post("/api/outages", json=body)
    assert answer.status_code == 201, answer.text
    return answer.json()


def test_whole_and_part_hours(client: TestClient, session: Session, plant: Plant) -> None:
    assert availability(session, plant, DAY) == [6.0] * 24
    _outage(client, plant, start_at=at(8), end_at=at(10, 30), available_mw=2.0)
    # 10:00-11:00: half an hour of 2 MW and half an hour of 6 MW
    assert availability(session, plant, DAY) == pytest.approx([6] * 8 + [2, 2, 4] + [6] * 13)
    # two short stops inside one hour
    _outage(client, plant, start_at=at(20, 15), end_at=at(20, 30))
    _outage(client, plant, start_at=at(20, 45), end_at=at(20, 48))
    assert availability(session, plant, DAY)[20] == pytest.approx(6 * 42 / 60)


def test_the_lowest_of_overlapping_records_counts(
    client: TestClient, session: Session, plant: Plant
) -> None:
    _outage(client, plant, start_at=at(8), end_at=at(12), available_mw=4.0)
    _outage(client, plant, start_at=at(9, 30), end_at=at(11), available_mw=1.0, reason="fault")
    day = availability(session, plant, DAY)
    assert day[7:13] == pytest.approx([6, 4, 2.5, 1, 4, 6])


def test_an_open_end(client: TestClient, session: Session, plant: Plant) -> None:
    row = _outage(client, plant, start_at=at(22), reason="water", available_mw=3.0)
    assert availability(session, plant, DAY) == [6.0] * 22 + [3.0] * 2
    assert availability(session, plant, DAY + timedelta(days=200)) == [3.0] * 24
    assert availability(session, plant, DAY - timedelta(days=1)) == [6.0] * 24

    body = {k: v for k, v in row.items() if k != "id"}
    changed = client.put(
        f"/api/outages/{row['id']}", json={**body, "end_at": at(1, 0, DAY + timedelta(days=1))}
    )
    assert changed.status_code == 200
    params = {"from": str(DAY), "to": str(DAY + timedelta(days=1))}
    hours = client.get(f"/api/plants/{plant.id}/availability", params=params).json()
    assert [h["mw"] for h in hours] == [6.0] * 22 + [3.0] * 3 + [6.0] * 23
    assert hours[0]["start"].startswith("2026-03-09T21:00")

    # a record that was wrong stays, but no longer counts
    client.put(f"/api/outages/{row['id']}", json={**body, "withdrawn": True})
    assert availability(session, plant, DAY) == [6.0] * 24
    log = session.scalars(select(AuditLog).where(AuditLog.object_type == "outage")).all()
    assert [entry.action for entry in log] == ["create", "update", "update"]


def test_a_lower_installed_power_wins(client: TestClient, session: Session, plant: Plant) -> None:
    _outage(client, plant, start_at=at(0), available_mw=5.0)
    plant.installed_mw = 4.0
    assert availability(session, plant, DAY) == [4.0] * 24


def test_refused_records(client: TestClient, plant: Plant, sign_in: SignIn) -> None:
    good = {"plant_id": plant.id, "reason": "fault", "start_at": at(8)}

    def problem(**values: Any) -> tuple[str, str]:
        answer = client.post("/api/outages", json={**good, **values})
        assert answer.status_code == 422
        found = answer.json()
        return found["code"], found["field"]

    assert problem(end_at=at(8)) == ("invalid_period", "end_at")
    assert problem(available_mw=6.5) == ("above_installed", "available_mw")
    assert problem(plant_id=999) == ("unknown_reference", "plant_id")
    no_zone = {**good, "start_at": "2026-03-10T08:00:00"}
    assert client.post("/api/outages", json=no_zone).status_code == 422
    params = {"from": "2026-03-01", "to": "2026-06-01"}
    url = f"/api/plants/{plant.id}/availability"
    assert client.get(url, params=params).status_code == 422
    sign_in(Role.VIEWER)
    assert client.get("/api/outages").status_code == 200
    assert client.post("/api/outages", json=good).status_code == 403
