# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Two organizations go through the day at the same time, with the real jobs and the simulators."""

import time
from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gridowl.conftest import SimClock
from gridowl.core import people
from gridowl.core.models import OrganizationKind, User
from gridowl.core.time import day_start, utc_now
from gridowl.forecast.models import ForecastRun
from gridowl.job_kinds import JOB_KINDS
from gridowl.jobs.models import Job, JobRun, RunState
from gridowl.jobs.scheduler import Scheduler
from gridowl.jobs.service import MOST_AT_ONCE
from gridowl.metering import readings
from gridowl.metering.models import Direction, Meter, Quality
from gridowl.offers import api, service
from gridowl.settings import Settings
from sim.demo import consumption
from sim.demo.seed import seed_master_data

CHOSEN = "a password of my own"
TODAY, DAY = date(2026, 4, 10), date(2026, 4, 11)
SCALE = {"North": 1.0, "South": 3.0}


@pytest.fixture
def clients(app: FastAPI) -> dict[str, TestClient]:
    return {name: TestClient(app) for name in SCALE}


def _open(session: Session, client: TestClient, name: str) -> User:
    email = f"{name.lower()}@example.com"
    _, token = people.create_organization(session, name, OrganizationKind.SUPPLIER, email, name)
    body = {"token": token, "password": CHOSEN}
    assert client.post("/api/welcome", json=body).status_code == 200
    login = {"email": email, "password": CHOSEN}
    assert client.post("/api/login", json=login).status_code == 200
    return session.scalars(select(User).where(User.email == email)).one()


def _steps(client: TestClient) -> list[str]:
    return [row["step"] for row in client.get("/api/first-steps").json() if not row["done"]]


def _readings(session: Session, organization_id: int, scale: float) -> None:
    start, end = day_start(TODAY - timedelta(days=16)), day_start(TODAY)
    own = select(Meter).where(
        Meter.organization_id == organization_id, Meter.kind == Direction.CONSUMPTION
    )
    for meter in session.scalars(own).all():
        frame = consumption.consumption(meter.external_id, start, end)
        stamps = pd.DatetimeIndex(frame.index)
        values = [
            readings.HourValue(stamp.to_pydatetime(), scale * kwh / 1000, 0.0, Quality.MEASURED)
            for stamp, kwh in zip(stamps, frame["consumption_kwh"], strict=True)
        ]
        readings.store(session, meter, values, "excel")
    session.commit()


def _wait(condition: Callable[[], bool]) -> None:
    limit = time.monotonic() + 40
    while not condition():
        assert time.monotonic() < limit, "timed out"
        time.sleep(0.02)


def test_two_organizations_through_the_day(
    app: FastAPI,
    clients: dict[str, TestClient],
    session: Session,
    settings: Settings,
    sim_http: TestClient,
    sim_clock: SimClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def now() -> datetime:
        return sim_clock.now

    monkeypatch.setattr(api, "utc_now", now)
    monkeypatch.setattr(service, "utc_now", now)
    users = {name: _open(session, client, name) for name, client in clients.items()}
    for name, user in users.items():
        assert _steps(clients[name])[0] == "party"
        assert len(_steps(clients[name])) == 8
        seed_master_data(session, user, settings)
        _readings(session, user.organization_id, SCALE[name])
        assert _steps(clients[name]) == ["limits", "forecast", "offer"]

    # both at once: a week of meter data for North, and the forecast of both
    scheduler = Scheduler(app.state.session_factory, JOB_KINDS, settings, clock=now, interval=60)
    scheduler.start()
    _wait(lambda: len(session.scalars(select(Job)).all()) == 2 * len(JOB_KINDS))
    session.rollback()

    def run(name: str, kind: str, **days: str) -> None:
        jobs = clients[name].get("/api/jobs").json()
        [job] = [job for job in jobs if job["kind"] == kind]
        assert clients[name].post(f"/api/jobs/{job['id']}/run", json=days).status_code == 202

    run("North", "meter-sync", first=str(TODAY - timedelta(days=7)), last=str(TODAY))
    for name in clients:
        run(name, "forecast-issue")
    scheduler.wake()

    def done() -> bool:
        session.rollback()
        left = JobRun.state.in_([RunState.QUEUED, RunState.RUNNING])
        return session.scalar(select(func.count()).where(left)) == 0

    _wait(done)
    scheduler.stop()
    assert set(session.scalars(select(JobRun.state))) == {RunState.OK}
    makers = select(ForecastRun.organization_id, func.count()).group_by(ForecastRun.organization_id)
    assert {count for _, count in session.execute(makers)} == {3}

    # the offers: each sees and approves its own
    offers: dict[str, dict[str, Any]] = {}
    for name, client in clients.items():
        units = client.get("/api/settlement-units").json()
        [unit] = [unit["id"] for unit in units if unit["name"] == "Demo Portfolio"]
        limits = {
            "min_price": 0,
            "max_price": 100,
            "warn_forecast_percent": 10,
            "warn_week_percent": 20,
        }
        assert client.put("/api/offer-settings", json=limits).status_code == 200
        body = {"settlement_unit_id": unit, "day": str(DAY), "source": "forecast"}
        offer = client.post("/api/offers", json=body).json()
        approved = client.post(f"/api/offers/{offer['id']}/approve").json()
        assert approved["state"] == "approved"
        offers[name] = approved
        assert _steps(client) == []
    north, south = offers["North"], offers["South"]
    assert south["total_lots"] == pytest.approx(3 * north["total_lots"], rel=0.01)
    foreign = clients["South"].post(f"/api/offers/{north['id']}/approve")
    assert foreign.status_code == 404
    assert clients["South"].get("/api/audit/filters").json()["people"] == [
        {"id": users["South"].id, "name": "South"}
    ]


def test_a_long_backfill_leaves_room(session: Session) -> None:
    """However much one organization asks for, the other one's job starts next."""
    from gridowl.jobs import service as jobs

    waiting: dict[str, list[int]] = {}
    for name, runs in (("North", 10), ("South", 1)):
        email = f"{name}@example.com"
        row, _ = people.create_organization(session, name, OrganizationKind.SUPPLIER, email, name)
        waiting[name] = []
        for n in range(runs):
            job = Job(
                organization_id=row.id,
                kind=f"kind-{n}",
                schedule="*:20",
                parameters={},
                created_at=utc_now(),
                updated_at=utc_now(),
            )
            session.add(job)
            session.flush()
            queued = JobRun(
                job_id=job.id,
                target_day=TODAY,
                state=RunState.QUEUED,
                created_at=utc_now(),
            )
            session.add(queued)
            session.flush()
            waiting[name].append(queued.id)
    session.commit()
    first = jobs.claim(session, utc_now())
    assert first == waiting["North"][0]
    assert jobs.claim(session, utc_now()) == waiting["South"][0]
    taken = [jobs.claim(session, utc_now()) for _ in range(3)]
    assert taken == [*waiting["North"][1:MOST_AT_ONCE], None, None]
