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
from gridowl.core.time import day_start
from gridowl.generation import api, plans
from gridowl.metering.models import Plant, SettlementUnit
from gridowl.settings import Settings
from sim.demo.seed import seed_master_data

DAY = date(2026, 3, 11)
NEXT = DAY + timedelta(days=1)


@pytest.fixture
def plant(
    session: Session, sign_in: SignIn, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> Plant:
    """6.4 MW and alone in its unit."""

    def now() -> datetime:
        return day_start(DAY) - timedelta(hours=10)

    monkeypatch.setattr(api, "utc_now", now)
    monkeypatch.setattr(plans, "utc_now", now)
    seed_master_data(session, sign_in(Role.OPERATOR), settings)
    return session.scalars(select(Plant).where(Plant.name == "Demo River Plant")).one()


def _new(client: TestClient, plant: Plant, source: str, day: date = DAY, **more: Any) -> Any:
    body = {"plant_id": plant.id, "day": str(day), "source": source, **more}
    return client.post("/api/plans", json=body)


def _mw(plan: dict[str, Any]) -> list[float]:
    return [hour["mw"] for hour in plan["hours"]]


def _outage(client: TestClient, plant: Plant, mw: float, day: date = DAY) -> None:
    body = {
        "plant_id": plant.id,
        "reason": "water",
        "start_at": day_start(day).isoformat(),
        "end_at": (day_start(day) + timedelta(hours=2)).isoformat(),
        "available_mw": mw,
    }
    assert client.post("/api/outages", json=body).status_code == 201


def test_three_ways_to_start(client: TestClient, plant: Plant) -> None:
    assert _new(client, plant, "yesterday").json()["code"] == "no_plan"
    assert _mw(_new(client, plant, "manual").json()) == [0.0] * 24
    _outage(client, plant, 2.57)
    second = _new(client, plant, "available").json()
    assert _mw(second) == [2.5, 2.5] + [6.4] * 22  # down, never above
    assert (second["version"], second["issues"]) == (2, [])

    _outage(client, plant, 1.0, NEXT)
    following = _new(client, plant, "yesterday", NEXT).json()
    assert _mw(following) == [1.0, 1.0] + [6.4] * 22  # cut to its own day
    copy = _new(client, plant, "copy", copy_of=second["id"]).json()
    assert _mw(copy) == _mw(second)
    params = {"plant_id": plant.id, "day": str(DAY)}
    states = [row["state"] for row in client.get("/api/plans", params=params).json()]
    assert states == ["draft", "cancelled", "cancelled"]
    assert _new(client, plant, "manual", DAY - timedelta(days=1)).json()["code"] == "day_passed"


def test_never_above_the_available_power(client: TestClient, plant: Plant) -> None:
    url = f"/api/plans/{_new(client, plant, 'manual').json()['id']}"
    assert client.put(url, json={"mw": [6.4] * 24}).status_code == 200
    refused = client.put(url, json={"mw": [6.4] * 23 + [6.5]})
    assert (refused.status_code, refused.json()["code"]) == (409, "plan_above_available")
    assert client.put(url, json={"mw": [1.0] * 23}).json()["code"] == "hours_incomplete"

    _outage(client, plant, 3.0)  # comes after the plan was made
    assert client.post(f"{url}/approve").json()["code"] == "plan_above_available"
    params = {"plant_id": plant.id, "day": str(DAY)}
    [plan] = client.get("/api/plans", params=params).json()
    assert plan["issues"] == [{"code": "above_available", "blocking": True, "periods": [1, 2]}]
    client.put(url, json={"mw": [3.0] * 24})
    assert client.post(f"{url}/approve").json()["state"] == "approved"
    assert client.put(url, json={"mw": [2.0] * 24}).json()["code"] == "not_a_draft"

    # and again after the approval: no file until there is a new version
    _outage(client, plant, 0.0)
    assert client.post(f"{url}/file").json()["code"] == "plan_above_available"


def _approved(client: TestClient, plant: Plant, mw: float) -> str:
    url = f"/api/plans/{_new(client, plant, 'manual').json()['id']}"
    client.put(url, json={"mw": [mw] * 24})
    assert client.post(f"{url}/approve").status_code == 200
    return url


def _step(client: TestClient) -> list[tuple[str, int, bool]]:
    rows = client.get("/api/today", params={"day": str(DAY)}).json()
    units = [row for row in rows if row["plant_id"]]
    assert all([step["step"] for step in row["steps"]] == ["scheduled"] for row in units)
    return [(row["name"], row["plant_id"], row["steps"][0]["done"]) for row in units]


def test_the_file_and_the_step_of_the_day(
    client: TestClient, session: Session, plant: Plant, sign_in: SignIn
) -> None:
    # the unlicensed plant notifies nothing
    assert _step(client) == [("Demo River Plant", plant.id, False)]
    url = _approved(client, plant, 2.5)
    answer = client.post(f"{url}/file")
    assert f'filename="KGUP_{DAY}_Demo-River-Plant_v1.csv"' in answer.headers["content-disposition"]
    rows = answer.content.decode("utf-8-sig").splitlines()
    assert rows[:2] == [
        "Tarih;Saat;UEVÇB EIC;KGÜP (MW)",
        "11.03.2026;00:00-01:00;DEMO-HYDRO-1;2,5",
    ]
    assert len(rows) == 25
    assert _step(client)[0][2]
    second = _approved(client, plant, 2.0)  # a correction needs its own file
    assert not _step(client)[0][2]
    assert client.post(f"{url}/file").json()["code"] == "not_approved"

    # a second plant of the same unit is part of the same file
    other = session.scalars(select(Plant).where(Plant.id != plant.id)).one()
    unit = session.get_one(SettlementUnit, plant.settlement_unit_id)
    assert _new(client, other, "manual").status_code == 201
    other.settlement_unit_id, other.schedule_notification = unit.id, True
    session.commit()
    assert client.post(f"{second}/file").json()["code"] == "unit_plan_missing"
    assert _step(client) == [("Demo River Plant", other.id, False)]
    third = _approved(client, other, 0.7)
    assert b";2,7\r\n" in client.post(f"{third}/file").content
    assert _step(client) == [("Demo River Plant", plant.id, True)]

    log = session.scalars(select(AuditLog).where(AuditLog.action == "export")).all()
    assert len(log) == 3  # the last file is written down for both plans
    unit.code = None
    session.commit()
    assert client.post(f"{second}/file").json()["code"] == "unit_code_missing"
    sign_in(Role.VIEWER)
    assert client.post(f"{second}/file").status_code == 403


def test_a_plant_that_notifies_nothing(client: TestClient, session: Session, plant: Plant) -> None:
    url = _approved(client, plant, 1.0)
    plant.schedule_notification = False
    session.commit()
    assert client.post(f"{url}/file").json()["code"] == "no_schedule"
    assert _step(client) == []
