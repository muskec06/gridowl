# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import date, timedelta
from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn, SimClock
from gridowl.connectors.models import ConnectorAccount
from gridowl.core.models import Role
from gridowl.core.time import day_start, market_day_period
from gridowl.job_kinds import JOB_KINDS
from gridowl.jobs.registry import JobContext
from gridowl.metering.models import Party
from gridowl.settings import Settings
from gridowl.settlement import service
from gridowl.settlement.models import SettledMeter, SettledReading, Settlement
from sim.demo.seed import seed_master_data
from sim.epys.app import EpysSimulator

FEBRUARY, MARCH, APRIL = date(2026, 2, 1), date(2026, 3, 1), date(2026, 4, 1)


@pytest.fixture
def account(
    session: Session,
    client: TestClient,
    sign_in: SignIn,
    settings: Settings,
    sim_http: TestClient,
    sim_clock: SimClock,
) -> ConnectorAccount:
    sim_clock.now = day_start(date(2026, 4, 9))
    seed_master_data(session, sign_in(Role.ADMIN), settings)
    data = {
        "name": "EPYS",
        "kind": "epys",
        "base_url": "http://sim/epys",
        "user_name": "demo",
        "password": "demo",
    }
    answer = client.post("/api/connector-accounts", json=data)
    assert (answer.status_code, answer.json()["code"]) == (422, "party_missing")
    party = session.scalars(select(Party).where(Party.name == "Demo Supply")).one()
    answer = client.post("/api/connector-accounts", json=data | {"party_id": party.id})
    assert answer.status_code == 201
    tested = client.post(f"/api/connector-accounts/{answer.json()['id']}/test")
    assert (tested.status_code, tested.json()) == (200, [])
    return session.scalars(
        select(ConnectorAccount).where(ConnectorAccount.party_id == party.id)
    ).one()


def _run(
    session: Session, settings: Settings, account: ConnectorAccount, clock: SimClock, months: int
) -> JobContext:
    context = JobContext(
        session=session,
        settings=settings,
        organization_id=account.organization_id,
        day=market_day_period(clock.now)[0],
        now=clock.now,
        backfill=False,
        parameters={"months_back": months},
    )
    counts = JOB_KINDS["settlement-data"].function(context)
    context.log(str(counts["versions"]))
    return context


def _versions(session: Session) -> list[tuple[date, date]]:
    query = select(Settlement.period, Settlement.version).order_by(Settlement.id)
    return [(period, version) for period, version in session.execute(query)]


def test_every_version_is_kept(
    session: Session,
    settings: Settings,
    account: ConnectorAccount,
    sim_clock: SimClock,
    sim_http: TestClient,
) -> None:
    party_id = cast(int, account.party_id)
    _run(session, settings, account, sim_clock, 2)
    assert _versions(session) == [(FEBRUARY, FEBRUARY), (FEBRUARY, MARCH), (MARCH, MARCH)]
    stored = session.scalar(select(func.count()).select_from(SettledReading))
    _run(session, settings, account, sim_clock, 2)  # nothing new
    assert session.scalar(select(func.count()).select_from(SettledReading)) == stored

    february, march = (service.latest(session, party_id, m) for m in (FEBRUARY, MARCH))
    assert february
    assert march
    assert february.version == MARCH
    unread = select(SettledMeter.code).where(SettledMeter.read.is_(False))
    assert session.scalars(unread.where(SettledMeter.settlement_id == february.id)).all() == []
    assert session.scalars(unread.where(SettledMeter.settlement_id == march.id)).all() == [
        "DEMO-METER-90000005"
    ]

    # the same version comes out again: it counts, and the old one stays
    simulator: EpysSimulator = cast(FastAPI, sim_http.app).state.epys
    sim_clock.now += timedelta(hours=2)
    simulator.republished[MARCH] = sim_clock.now
    _run(session, settings, account, sim_clock, 1)
    assert _versions(session)[3:] == [(MARCH, MARCH)]
    again = service.latest(session, party_id, MARCH)
    assert again
    assert again.id != march.id
    assert service.latest(session, party_id, APRIL) is None


def test_an_error_leaves_no_half_version(
    session: Session,
    settings: Settings,
    account: ConnectorAccount,
    sim_clock: SimClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    party_id = cast(int, account.party_id)
    monkeypatch.setattr("sim.epys.app.READINGS", "v1/elsewhere")
    context = _run(session, settings, account, sim_clock, 1)
    assert context.error == "connector_refused"
    session.refresh(account)
    assert account.last_error == "connector_refused"
    assert service.latest(session, party_id, MARCH) is None
