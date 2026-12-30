# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import date, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.core.models import AuditLog, Role, User
from gridowl.core.time import day_hours, day_start
from gridowl.forecast.models import ForecastRun, ForecastValue, Method
from gridowl.metering import readings
from gridowl.metering.models import Meter, Quality, SettlementUnit
from gridowl.offers import api, service
from gridowl.settings import Settings
from sim.demo.seed import seed_master_data

TODAY, DAY = date(2026, 3, 10), date(2026, 3, 11)
NOW = day_start(TODAY) + timedelta(hours=11)


@pytest.fixture
def unit(
    session: Session, sign_in: SignIn, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> SettlementUnit:
    def now() -> datetime:
        return NOW

    monkeypatch.setattr(api, "utc_now", now)
    monkeypatch.setattr(service, "utc_now", now)
    user: User = sign_in(Role.OPERATOR)
    seed_master_data(session, user, settings)
    query = select(SettlementUnit).where(SettlementUnit.name == "Demo Portfolio")
    return session.scalars(query).one()


def _steps(client: TestClient, day: date = DAY) -> dict[str, dict[str, Any]]:
    [unit, plant] = client.get("/api/today", params={"day": str(day)}).json()
    assert (unit["plant_id"], plant["name"]) == (None, "Demo River Plant")
    assert unit["name"] == "Demo Portfolio"
    return {step["step"]: step for step in unit["steps"]}


def _read(session: Session, unit: SettlementUnit, quality: Quality, hours: int) -> None:
    """Every meter has the hours up to the last one, which has the quality."""
    for meter in session.scalars(select(Meter).where(Meter.settlement_unit_id == unit.id)):
        meter.arrival_hours = 24
        end = NOW - timedelta(hours=24)
        times = [end - timedelta(hours=n) for n in range(hours, 0, -1)]
        values = [readings.HourValue(hour, 0.4, 0.0, Quality.MEASURED) for hour in times]
        values[-1] = readings.HourValue(times[-1], 0.4, 0.0, quality)
        readings.store(session, meter, values, "excel")
    session.commit()


def test_the_steps_of_a_day(client: TestClient, session: Session, unit: SettlementUnit) -> None:
    nothing = _steps(client)
    assert list(nothing) == [
        "readings",
        "forecast",
        "prepared",
        "approved",
        "exported",
        "scheduled",
    ]
    assert not any(step["done"] or step["at"] for step in nothing.values())
    # 10:00 in Istanbul on the day before delivery
    assert nothing["readings"]["due_at"].startswith("2026-03-10T07:00:00")

    _read(session, unit, Quality.FILLED, 200)
    assert _steps(client)["readings"] | {"due_at": ""} == {
        "step": "readings",
        "done": False,
        "at": None,
        "due_at": "",
        "lacking_hours": 1,
        "simple": False,
    }
    _read(session, unit, Quality.MEASURED, 1)
    assert _steps(client)["readings"]["done"]

    run = ForecastRun(
        organization_id=unit.organization_id,
        settlement_unit_id=unit.id,
        day=DAY,
        issued_at=NOW - timedelta(minutes=30),
        method=Method.WEEK_MEAN,
        input_hash="0" * 64,
        known_until=NOW,
        filled_share=0,
        correction=1,
        values=[ForecastValue(hour=h, mwh=2.0, uncorrected_mwh=2.0) for h in day_hours(DAY)],
    )
    session.add(run)
    session.commit()
    said = _steps(client)["forecast"]
    assert (said["done"], said["simple"]) == (True, True)
    assert said["at"].startswith((NOW - timedelta(minutes=30)).isoformat()[:16])

    def done() -> list[bool]:
        return [step["done"] for step in list(_steps(client).values())[2:]]

    body = {"settlement_unit_id": unit.id, "day": str(DAY), "source": "forecast"}

    def offer() -> str:
        url = f"/api/offers/{client.post('/api/offers', json=body).json()['id']}"
        client.put(url, json={"lots": [20] * 24, "min_price": 0, "max_price": 100})
        return url

    first = offer()
    assert done() == [True, False, False, False]
    client.post(f"{first}/approve")
    client.post(f"{first}/files/schedule")  # not the offer itself
    assert done() == [True, True, False, True]
    client.post(f"{first}/files/hourly_offer")
    assert done() == [True, True, True, True]
    # a correction must be exported again
    client.post(f"{offer()}/approve")
    assert done() == [True, True, False, False]
    # other days are not touched
    assert not _steps(client, DAY + timedelta(days=1))["forecast"]["done"]


def test_deadlines_belong_to_the_organization(
    client: TestClient, session: Session, unit: SettlementUnit, sign_in: SignIn
) -> None:
    default = client.get("/api/deadlines").json()
    for approved in ("11:50", "11:55"):
        body = default | {"approved": approved}
        assert client.put("/api/deadlines", json=body).json() == body
        assert client.get("/api/deadlines").json() == body
    assert _steps(client)["approved"]["due_at"].startswith("2026-03-10T08:55:00")
    for wrong in ("24:00", "9:30", "", None):
        assert client.put("/api/deadlines", json=body | {"approved": wrong}).status_code == 422
    log = select(AuditLog).where(AuditLog.object_type == "loop_deadlines").order_by(AuditLog.id)
    first, second = session.scalars(log).all()
    assert first.before is None
    assert second.before is not None
    assert second.before["approved"] == "11:50"
    sign_in(Role.VIEWER)
    assert client.get("/api/today", params={"day": str(DAY)}).status_code == 200
    assert client.put("/api/deadlines", json=default).status_code == 403
