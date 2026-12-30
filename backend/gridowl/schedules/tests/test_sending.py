# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""KGÜP and EAK against the simulated TPYS."""

from datetime import date, timedelta
from decimal import Decimal
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn, SimClock
from gridowl.connectors.base import ParticipantRole
from gridowl.core.models import AuditLog, Role, User
from gridowl.core.time import day_hours, day_start
from gridowl.generation import plans
from gridowl.generation.models import (
    Outage,
    OutageReason,
    Plan,
    PlanHour,
    PlanSource,
    PlanState,
)
from gridowl.metering.models import (
    Direction,
    LicenseType,
    Party,
    Plant,
    SettlementUnit,
    Technology,
)
from gridowl.notify import events
from gridowl.offers.models import Offer, OfferHour, OfferSource, OfferState
from gridowl.schedules import api, service
from sim.tpys.app import TpysSimulator

TODAY = date(2026, 4, 10)
DAY = TODAY + timedelta(days=1)
URL = "/api/system-notice"
MW = 300.0  # installed, as the simulator has it


@pytest.fixture
def user(sign_in: SignIn) -> User:
    return sign_in(Role.ADMIN)


@pytest.fixture(autouse=True)
def clock(sim_clock: SimClock, sim_http: TestClient, monkeypatch: pytest.MonkeyPatch) -> SimClock:
    """Both windows are open."""
    for module in (api, service, plans):
        monkeypatch.setattr(module, "utc_now", sim_clock)
    sim_clock.now = day_start(TODAY) + timedelta(hours=14, minutes=30)
    return sim_clock


@pytest.fixture
def simulator(sim_http: TestClient) -> TpysSimulator:
    found: TpysSimulator = cast(FastAPI, sim_http.app).state.tpys
    found.capacity[2] = Decimal(300)
    return found


@pytest.fixture
def party(session: Session, user: User, client: TestClient) -> Party:
    row = Party(
        organization_id=user.organization_id,
        name="Demo Power",
        code="DEMO-PARTY",
        role=ParticipantRole.GENERATOR,
    )
    session.add(row)
    session.commit()
    account = {
        "name": "TPYS",
        "kind": "tpys",
        "base_url": "http://sim/tpys/dgp",
        "user_name": "demo",
        "password": "demo",
        "mode": "approve",
        "party_id": row.id,
    }
    assert client.post("/api/connector-accounts", json=account).status_code == 201
    return row


def _unit(session: Session, party: Party, code: str, number: int, kind: Direction) -> Any:
    row = SettlementUnit(
        organization_id=party.organization_id,
        party_id=party.id,
        name=code,
        code=code,
        tpys_number=number,
        direction=kind,
    )
    session.add(row)
    session.commit()
    return row


@pytest.fixture
def plant(session: Session, party: Party) -> Plant:
    unit = _unit(session, party, "DEMO-HYDRO-1", 2, Direction.GENERATION)
    row = Plant(
        organization_id=party.organization_id,
        name="River",
        technology=Technology.HYDRO,
        license_type=LicenseType.LICENSED,
        installed_mw=MW,
        settlement_unit_id=unit.id,
        schedule_notification=True,
    )
    session.add(row)
    session.commit()
    return row


def _approve(session: Session, plant: Plant, mw: float) -> Plan:
    versions = plans.plans_of(session, plant, DAY)
    for older in versions:
        older.state = PlanState.CANCELLED
    session.flush()
    row = Plan(
        organization_id=plant.organization_id,
        plant_id=plant.id,
        day=DAY,
        version=len(versions) + 1,
        state=PlanState.APPROVED,
        source=PlanSource.MANUAL,
        hours=[PlanHour(hour=hour, tenths=round(mw * 10)) for hour in day_hours(DAY)],
    )
    session.add(row)
    session.commit()
    return row


def _outage(session: Session, plant: Plant, mw: float, reason: OutageReason, hours: int) -> None:
    start = day_start(DAY)
    session.add(
        Outage(
            organization_id=plant.organization_id,
            plant_id=plant.id,
            start_at=start,
            end_at=start + timedelta(hours=hours),
            available_mw=mw,
            reason=reason,
        )
    )
    session.commit()


class Desk:
    def __init__(self, client: TestClient, unit_id: int, kind: str) -> None:
        self.client, self.kind = client, kind
        self.at = {"settlement_unit_id": unit_id, "day": str(DAY), "kind": kind}

    def look(self) -> dict[str, Any]:
        return self.client.get(f"{URL}/preview", params=self.at).json()

    def body(self, **change: Any) -> dict[str, Any]:
        seen = self.look()
        total = round(sum(seen["megawatts"]), 3)
        return self.at | {"seen": seen["seen"], "total_mwh": total} | change

    def _mine(self, answer: dict[str, Any]) -> dict[str, Any]:
        """The notice of the kind, or the refusal."""
        if "code" in answer:
            return answer
        return next(row for row in answer["notices"] if row["kind"] == self.kind)

    def send(self, body: dict[str, Any] | None = None) -> dict[str, Any]:
        return self._mine(self.client.post(f"{URL}/send", json=body or self.body()).json())

    def check(self) -> dict[str, Any]:
        return self._mine(self.client.post(f"{URL}/check", json=self.at).json())

    def now(self) -> dict[str, Any]:
        return self._mine(self.client.get(URL, params=self.at).json())


@pytest.fixture
def kgup(client: TestClient, plant: Plant) -> Desk:
    return Desk(client, plant.settlement_unit_id or 0, "schedule")


@pytest.fixture
def eak(client: TestClient, plant: Plant, simulator: TpysSimulator) -> Desk:
    return Desk(client, plant.settlement_unit_id or 0, "availability")


def test_a_schedule_is_sent_and_read_back(
    kgup: Desk, plant: Plant, session: Session, simulator: TpysSimulator
) -> None:
    assert kgup.look()["code"] == "unit_plan_missing"
    assert kgup.now() == {"kind": "schedule", "current": False, "last": None}
    plan = _approve(session, plant, 12.3)
    seen = kgup.look()
    assert (seen["megawatts"], seen["held"], seen["limit"]) == ([12.3] * 24, None, None)
    assert (seen["problems"], seen["needs_reason"]) == ([], False)
    sent = kgup.send()
    assert (sent["current"], sent["last"]["state"]) == (True, "confirmed")
    assert (sent["last"]["found"], sent["last"]["started_by"]) == (False, "Demo admin")
    assert [float(mw) for mw in simulator.kgup[DAY]["DEMO-HYDRO-1"]] == [12.3] * 24
    query = select(AuditLog).where(AuditLog.object_type == "schedule_sending")
    [departed, result] = session.scalars(query.order_by(AuditLog.id))
    assert (departed.action, result.action) == ("send", "result")
    assert departed.after
    assert departed.after["sources"] == [plan.id]

    _approve(session, plant, 11)  # another version: what TPYS holds is out of date
    assert kgup.now()["current"] is False
    assert kgup.send()["current"] is True


def test_a_click_too_many(
    kgup: Desk, plant: Plant, session: Session, simulator: TpysSimulator
) -> None:
    _approve(session, plant, 12)
    body = kgup.body()
    assert kgup.send(body)["last"]["state"] == "confirmed"
    simulator.kgup.clear()
    assert kgup.send(body)["last"]["state"] == "confirmed"  # it was gone, so this is a new one
    assert kgup.send(body)["code"] == "send_same"
    assert kgup.now()["current"] is True


def test_what_was_not_seen_does_not_go_out(
    kgup: Desk, plant: Plant, session: Session, simulator: TpysSimulator, clock: SimClock
) -> None:
    _approve(session, plant, 12)
    body = kgup.body()
    assert kgup.send(body | {"total_mwh": 287.9})["code"] == "send_total"
    _approve(session, plant, 12)  # the same numbers, but another version
    assert kgup.send(body)["code"] == "send_changed"
    body = kgup.body()
    clock.now = day_start(TODAY) + timedelta(hours=15, minutes=30)
    assert kgup.send(body)["code"] == "send_closed"
    assert kgup.look()["problems"] == ["send_closed"]
    assert (simulator.kgup, kgup.now()["last"]) == ({}, None)


def test_a_lost_answer(
    kgup: Desk, plant: Plant, session: Session, simulator: TpysSimulator, clock: SimClock
) -> None:
    _approve(session, plant, 12)
    simulator.drop_next_message = True
    body = kgup.body()
    last = kgup.send(body)["last"]
    assert (last["state"], last["error"]) == ("unknown", "connector_unknown")
    assert kgup.send(body)["code"] == "send_open"
    assert kgup.look()["problems"] == ["send_open"]
    assert kgup.check()["last"]["state"] == "unknown"  # it may still come in
    clock.now += timedelta(minutes=2)
    last = kgup.check()["last"]
    assert (last["state"], last["error"]) == ("failed", "send_not_arrived")

    simulator.lose_next_answer = True  # this one arrives, and reading back shows it
    assert kgup.send()["last"]["state"] == "confirmed"


def test_the_step_of_the_day_and_the_notification(
    client: TestClient,
    eak: Desk,
    kgup: Desk,
    plant: Plant,
    session: Session,
    simulator: TpysSimulator,
    clock: SimClock,
) -> None:
    def step() -> tuple[str, bool]:
        [unit] = client.get("/api/today", params={"day": str(DAY)}).json()
        [only] = unit["steps"]
        return only["step"], only["done"]

    def events_now() -> list[dict[str, Any]]:
        found = events.current(session, plant.organization_id, clock.now)
        return [event.data for event in found if event.kind == "notice_trouble"]

    _approve(session, plant, 12)
    kgup.send()
    assert step() == ("notified", False)  # the EAK is still to come
    simulator.drop_next_message = True
    eak.send()
    assert (step(), len(events_now())) == (("notified", False), 1)
    assert events_now()[0] == {
        "unit": "DEMO-HYDRO-1",
        "unit_id": plant.settlement_unit_id,
        "day": str(DAY),
        "plant_id": plant.id,
    }
    clock.now += timedelta(minutes=2)
    eak.check()
    assert eak.send()["last"]["state"] == "confirmed"
    assert (step(), events_now()) == (("notified", True), [])
    _approve(session, plant, 11)
    assert step() == ("notified", False)


def test_what_somebody_uploaded_by_hand_is_found(
    kgup: Desk, plant: Plant, session: Session, simulator: TpysSimulator
) -> None:
    assert kgup.check()["last"] is None
    _approve(session, plant, 12)
    kgup.send()
    held = simulator.kgup[DAY]["DEMO-HYDRO-1"]
    simulator.kgup[DAY]["DEMO-HYDRO-1"] = tuple(mw / 2 for mw in held)
    assert kgup.check()["last"]["state"] == "different"
    _approve(session, plant, 6)
    found = kgup.check()
    assert (found["current"], found["last"]["found"]) == (True, True)


def test_the_availability_tells_why(
    eak: Desk, plant: Plant, session: Session, simulator: TpysSimulator
) -> None:
    _outage(session, plant, 100.5, OutageReason.WATER, 2)
    seen = eak.look()
    assert seen["megawatts"] == [100.5] * 2 + [MW] * 22
    assert (seen["lacking"][:3], seen["needs_reason"]) == ([199.5, 199.5, 0], False)
    _outage(session, plant, 50, OutageReason.FAULT, 1)
    body = eak.body()
    assert eak.look()["needs_reason"] is True
    assert eak.send(body)["code"] == "reason_missing"
    sent = eak.send(body | {"reason": "external"})  # the simulator checks the sum
    assert (sent["current"], sent["last"]["state"]) == (True, "confirmed")
    assert [float(mw) for mw in simulator.eak[DAY]["DEMO-HYDRO-1"][:3]] == [50, 100.5, 300]


def _outdated(session: Session, plant: Plant, clock: SimClock) -> bool:
    found = events.current(session, plant.organization_id, clock.now)
    return any(event.kind == "eak_outdated" for event in found)


def test_an_outage_that_begins_is_shortened_and_ends(
    eak: Desk,
    kgup: Desk,
    plant: Plant,
    session: Session,
    simulator: TpysSimulator,
    clock: SimClock,
) -> None:
    def stored() -> list[float]:
        return [float(mw) for mw in simulator.eak[DAY]["DEMO-HYDRO-1"]]

    _approve(session, plant, 200)
    eak.send()
    kgup.send()
    clock.now = day_start(DAY) + timedelta(hours=9, minutes=30)
    assert (eak.now()["current"], _outdated(session, plant, clock)) == (True, False)

    # it begins: from half past nine nothing works, until eight in the evening
    outage = Outage(
        organization_id=plant.organization_id,
        plant_id=plant.id,
        start_at=clock.now,
        end_at=day_start(DAY) + timedelta(hours=20),
        available_mw=0,
        reason=OutageReason.FAULT,
    )
    session.add(outage)
    session.commit()
    assert (eak.now()["current"], _outdated(session, plant, clock)) == (False, True)
    seen = eak.look()
    assert (seen["justified"], seen["fixed"], seen["problems"]) == (True, 10, [])
    assert seen["below"] == list(range(11, 21))  # the KGÜP of 200 MW stands above it
    assert seen["megawatts"] == [MW] * 10 + [0] * 10 + [MW] * 4  # the running hour stays
    body = eak.body(reason="external")
    assert eak.send(body)["code"] == "explanation_missing"
    assert eak.send(body | {"explanation": "  "})["code"] == "explanation_missing"
    sent = eak.send(body | {"explanation": "Turbine tripped"})
    assert (sent["current"], sent["last"]["explanation"]) == (True, "Turbine tripped")
    assert stored() == [MW] * 10 + [0] * 10 + [MW] * 4
    assert _outdated(session, plant, clock) is False

    # it is shortened: the plant is back at two
    outage.end_at = day_start(DAY) + timedelta(hours=14)
    session.commit()
    clock.now += timedelta(hours=2)
    assert _outdated(session, plant, clock) is True
    assert eak.send(eak.body(reason="external", explanation="Back earlier"))["current"] is True
    assert stored() == [MW] * 10 + [0] * 4 + [MW] * 10

    # it ends while the hour from one is running: only that hour differs, and it cannot change
    clock.now = day_start(DAY) + timedelta(hours=13, minutes=15)
    outage.end_at = clock.now
    session.commit()
    assert (eak.now()["current"], _outdated(session, plant, clock)) == (True, False)
    assert eak.look()["problems"] == ["send_same"]


def test_after_the_window_only_a_stored_availability_changes(
    eak: Desk, plant: Plant, session: Session, clock: SimClock
) -> None:
    clock.now = day_start(DAY) - timedelta(hours=2)
    assert eak.look()["problems"] == ["eak_nothing_stored"]
    clock.now = day_start(DAY + timedelta(days=1))
    assert eak.look()["problems"] == ["send_closed"]


def test_no_schedule_above_the_availability(
    eak: Desk, kgup: Desk, plant: Plant, session: Session
) -> None:
    _outage(session, plant, 100, OutageReason.WATER, 2)
    eak.send()
    outage = session.scalars(select(Outage)).one()
    outage.withdrawn = True
    session.commit()
    _approve(session, plant, 101)
    seen = kgup.look()
    assert (seen["problems"], seen["limit"][:3]) == (["schedule_above_eak"], [100, 100, 300])
    assert kgup.send()["code"] == "schedule_above_eak"
    assert eak.now()["current"] is False
    eak.send()
    assert kgup.send()["last"]["state"] == "confirmed"


def test_a_supplier_notifies_what_it_offered(
    client: TestClient, session: Session, party: Party, simulator: TpysSimulator
) -> None:
    unit = _unit(session, party, "DEMO-UNIT-1", 1, Direction.CONSUMPTION)
    desk = Desk(client, unit.id, "schedule")
    assert desk.look()["code"] == "send_nothing"
    assert Desk(client, unit.id, "availability").look()["code"] == "no_schedule"
    offer = Offer(
        organization_id=party.organization_id,
        settlement_unit_id=unit.id,
        day=DAY,
        version=1,
        state=OfferState.APPROVED,
        source=OfferSource.MANUAL,
        min_price=0.0,
        max_price=3400.0,
        hours=[OfferHour(hour=hour, lots=42) for hour in day_hours(DAY)],
    )
    session.add(offer)
    session.commit()
    assert desk.send()["last"]["state"] == "confirmed"
    assert [float(mw) for mw in simulator.kgup[DAY]["DEMO-UNIT-1"]] == [-4.2] * 24


def test_master_data_that_the_message_needs(
    eak: Desk, kgup: Desk, plant: Plant, party: Party, session: Session
) -> None:
    _approve(session, plant, 12)
    party.role = None
    unit = session.get_one(SettlementUnit, plant.settlement_unit_id)
    unit.tpys_number = None
    session.commit()
    assert kgup.send()["code"] == "party_identity_missing"
    assert eak.send()["code"] == "tpys_number_missing"
    unit.code = None
    session.commit()
    assert eak.send()["code"] == "unit_code_missing"


def test_who_may_send(
    client: TestClient, kgup: Desk, plant: Plant, session: Session, sign_in: SignIn
) -> None:
    _approve(session, plant, 12)
    body = kgup.body()
    accounts = client.get("/api/connector-accounts").json()
    path = f"/api/connector-accounts/{accounts[0]['id']}"
    keep = ("name", "kind", "base_url", "user_name", "party_id")
    data = {key: accounts[0][key] for key in keep}
    assert client.put(path, json=data | {"mode": "prepare"}).status_code == 200
    assert kgup.send(body)["code"] == "connector_prepare_only"
    assert kgup.look()["problems"] == []  # reading is allowed
    sign_in(Role.VIEWER)
    assert client.get(URL, params=kgup.at).json()["mode"] == "prepare"
    for answer in (
        client.get(f"{URL}/preview", params=kgup.at),
        client.post(f"{URL}/send", json=body),
        client.post(f"{URL}/check", json=kgup.at),
    ):
        assert answer.status_code == 403


def test_without_a_connection(client: TestClient, session: Session, user: User) -> None:
    party = Party(organization_id=user.organization_id, name="Another")
    session.add(party)
    session.commit()
    unit = _unit(session, party, "X", 9, Direction.CONSUMPTION)
    desk = Desk(client, unit.id, "schedule")
    assert client.get(URL, params=desk.at).json()["mode"] is None
    assert desk.look()["code"] == "no_tpys"
