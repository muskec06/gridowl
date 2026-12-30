# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn, SimClock
from gridowl.connectors.base import Instruction, Regulation
from gridowl.core.models import Role
from gridowl.core.time import day_start
from gridowl.job_kinds import JOB_KINDS
from gridowl.jobs.registry import JobContext
from gridowl.metering.models import Party, Plant
from gridowl.schedules.models import UnitInstruction
from gridowl.settings import Settings
from sim.demo.seed import seed_master_data
from sim.tpys.app import TpysSimulator

TODAY = date(2026, 4, 10)
START = day_start(TODAY) + timedelta(hours=13, minutes=30)
HYDRO = "DEMO-HYDRO-1"


@pytest.fixture
def simulator(sim_http: TestClient, sim_clock: SimClock) -> TpysSimulator:
    sim_clock.now = day_start(TODAY) + timedelta(hours=18)
    found: TpysSimulator = cast(FastAPI, sim_http.app).state.tpys
    found.instructions = {TODAY - timedelta(days=n): [] for n in range(3)}
    return found


@pytest.fixture
def plant(
    session: Session,
    client: TestClient,
    sign_in: SignIn,
    settings: Settings,
    simulator: TpysSimulator,
) -> Plant:
    """The river plant is in the aggregator's portfolio, whose connection only reads."""
    seed_master_data(session, sign_in(Role.ADMIN), settings)
    party = session.scalars(select(Party).where(Party.name == "Demo Aggregator")).one()
    account = {
        "name": "TPYS",
        "kind": "tpys",
        "base_url": "http://sim/tpys/dgp",
        "user_name": "demo",
        "password": "demo",
        "party_id": party.id,
    }
    assert client.post("/api/connector-accounts", json=account).status_code == 201
    return session.scalars(select(Plant).where(Plant.name == "Demo River Plant")).one()


def _run(
    session: Session, settings: Settings, plant: Plant, clock: SimClock, kind: str = "operator-data"
) -> dict[str, int]:
    context = JobContext(
        session=session,
        settings=settings,
        organization_id=plant.organization_id,
        day=TODAY,
        now=clock.now,
        backfill=kind != "operator-data",
        parameters={},
    )
    counts = JOB_KINDS[kind].function(context)
    assert context.error is None, context.lines
    return counts


def _told(number: str, regulation: Regulation, minutes: int, mw: str) -> Instruction:
    end = START + timedelta(minutes=minutes)
    return Instruction(number, HYDRO, regulation, START, end, Decimal(mw))


def test_instructions_beside_the_plan(
    client: TestClient,
    session: Session,
    settings: Settings,
    plant: Plant,
    simulator: TpysSimulator,
    sim_clock: SimClock,
) -> None:
    def shown() -> dict[str, Any]:
        at = {"settlement_unit_id": plant.settlement_unit_id, "day": str(TODAY)}
        return client.get("/api/system-notice/instructions", params=at).json()

    assert shown() == {"connected": True, "items": [], "change": [0] * 24, "plants": 1}
    up, down = _told("1", Regulation.UP, 90, "2"), _told("2", Regulation.DOWN, 30, "1")
    simulator.instructions[TODAY] = [up, down]
    _run(session, settings, plant, sim_clock)
    found = shown()
    assert [(row["number"], row["regulation"]) for row in found["items"]] == [
        ("1", "up"),
        ("2", "down"),
    ]
    assert found["change"][12:16] == [0, 0.5, 2, 0]  # half an hour of +2 and of -1, then +2
    assert _run(session, settings, plant, sim_clock) == {"new": 0, "changed": 0}

    # one is cut short and the other one taken back
    simulator.instructions[TODAY] = [_told("1", Regulation.UP, 30, "2")]
    assert _run(session, settings, plant, sim_clock) == {"new": 0, "changed": 2}
    assert shown()["change"][12:16] == [0, 1, 0, 0]
    simulator.instructions[TODAY] = []
    assert _run(session, settings, plant, sim_clock) == {"new": 0, "changed": 1}
    assert shown()["items"] == []
    simulator.instructions[TODAY] = [up]  # and it comes back
    _run(session, settings, plant, sim_clock)
    rows = session.scalars(select(UnitInstruction).where(UnitInstruction.number == "1"))
    assert [(row.version, row.current) for row in rows] == [(1, False), (2, False), (3, True)]


def test_a_price_that_tpys_says_differently(
    client: TestClient,
    session: Session,
    settings: Settings,
    plant: Plant,
    simulator: TpysSimulator,
    sim_clock: SimClock,
) -> None:
    def hours() -> list[dict[str, Any]]:
        return client.get("/api/market", params={"day": str(TODAY)}).json()["hours"]

    _run(session, settings, plant, sim_clock, "market-balancing")
    assert not any(hour["operator_differs"] for hour in hours())
    simulator.smf_slip = 12.5
    _run(session, settings, plant, sim_clock)
    found = hours()
    assert [hour["operator_differs"] for hour in found] == [True] + [False] * 23
    assert found[0]["operator_smf"] == pytest.approx(found[0]["smf"] + 12.5)
    assert found[20]["operator_smf"] is None
