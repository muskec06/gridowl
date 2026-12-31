# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import date, datetime, timedelta
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn, SimClock
from gridowl.connectors.models import ConnectorAccount
from gridowl.core.models import Organization, OrganizationKind, Role
from gridowl.core.time import day_start, market_day_period
from gridowl.job_kinds import JOB_KINDS
from gridowl.jobs.registry import JobContext
from gridowl.metering import readings
from gridowl.metering.models import Direction, Meter, MeterReading, Party, Quality
from gridowl.metering.readings import HourValue
from gridowl.notify import events
from gridowl.settings import Settings
from gridowl.settlement import service
from gridowl.settlement.models import SettledMeter, SettledReading, Settlement
from sim.demo.consumption import consumption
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


def _own_readings(session: Session, first: date, last: date) -> None:
    """What the portals would have delivered."""
    start, end = day_start(first), day_start(last + timedelta(days=1))
    for meter in session.scalars(select(Meter).where(Meter.kind == Direction.CONSUMPTION)):
        frame = consumption(meter.external_id, start, end)["consumption_kwh"]
        values = [
            HourValue(hour, float(kwh) / 1000, 0.0, Quality.MEASURED)
            for hour, kwh in zip(day_hours_of(start, end), frame, strict=True)
        ]
        readings.store(session, meter, values, "excel")
    session.commit()


def day_hours_of(start: datetime, end: datetime) -> list[datetime]:
    return [start + timedelta(hours=n) for n in range(int((end - start) / timedelta(hours=1)))]


def test_the_month_beside_the_own_readings(
    client: TestClient,
    session: Session,
    settings: Settings,
    account: ConnectorAccount,
    sim_clock: SimClock,
) -> None:
    def months() -> dict[str, Any]:
        return client.get("/api/settlement/months").json()

    assert months() == {"connected": True, "months": []}
    at = {"party_id": account.party_id, "period": str(MARCH)}
    assert client.get("/api/settlement/comparison", params=at).status_code == 404
    _own_readings(session, MARCH, date(2026, 3, 31))
    meters = {meter.name: meter for meter in session.scalars(select(Meter))}
    stand_in = HourValue(day_start(MARCH), 5.0, None, Quality.FILLED)
    outlet = meters["Demo Outlet"]
    session.execute(delete(MeterReading).where(MeterReading.meter_id == outlet.id))
    readings.store(session, outlet, [stand_in], "fill")
    meters["Demo Mall"].code = None  # nobody has entered it
    session.commit()

    _run(session, settings, account, sim_clock, 1)
    party = {"party_id": account.party_id, "party": "Demo Supply"}
    assert months()["months"] == [party | {"period": str(MARCH)}]
    answer = client.get("/api/settlement/comparison", params=at).json()
    assert [row["version"] for row in answer["versions"]] == [str(MARCH)]
    rows = {row["name"]: row for row in answer["meters"]}
    fields = ("state", "hours_apart", "hours_not_approved", "hours_not_read", "hours_filled")
    assert {name: tuple(row[field] for field in fields) for name, row in rows.items()} == {
        "Demo Mall": ("absent", 0, 31 * 24, 0, 0),
        "Demo Outlet": ("differs", 1, 0, 31 * 24 - 1, 1),
        "Demo Hypermarket": ("differs", 5 * 24, 0, 0, 0),
        "Demo Office Park": ("differs", 0, 24, 0, 0),
        "Demo Cold Store": ("unread", 0, 31 * 24, 0, 0),
        "Demo River Plant meter": ("empty", 0, 0, 31 * 24, 0),
        "Demo Solar Plant meter": ("empty", 0, 0, 31 * 24, 0),
        None: ("unknown", 0, 0, 31 * 24, 0),
    }
    assert rows[None]["code"] == "DEMO-METER-90000001"
    higher = rows["Demo Hypermarket"]
    assert 0 < higher["approved_mwh"] - higher["own_mwh"] < 0.02 * higher["own_mwh"]
    assert higher["settled_mwh"] == pytest.approx(higher["approved_mwh"] * 1.01, rel=1e-4)
    assert rows["Demo Cold Store"]["approved_mwh"] is None
    assert rows["Demo River Plant meter"]["kind"] == "generation"

    def hours(name: str) -> list[dict[str, Any]]:
        path = f"/api/settlement/comparison/{meters[name].id}"
        return client.get(path, params=at).json()

    pairs = hours("Demo Hypermarket")
    apart = [n // 24 + 1 for n, pair in enumerate(pairs) if pair["apart"]]
    assert (len(pairs), sorted(set(apart)), len(apart)) == (31 * 24, [10, 11, 12, 13, 14], 5 * 24)
    office = hours("Demo Office Park")
    assert [n // 24 + 1 for n, pair in enumerate(office) if pair["approved_mwh"] is None] == [
        20
    ] * 24
    first = hours("Demo Outlet")[0]
    assert (first["filled"], first["own_mwh"], first["apart"]) == (True, 5, True)


def test_a_correction_is_told_once_it_changes_something(
    client: TestClient,
    session: Session,
    settings: Settings,
    account: ConnectorAccount,
    sim_clock: SimClock,
    sim_http: TestClient,
) -> None:
    def told() -> list[dict[str, Any]]:
        found = events.current(session, account.organization_id, sim_clock.now)
        return [event.data for event in found if event.kind == "settlement_changed"]

    _run(session, settings, account, sim_clock, 2)  # two versions of February at once
    assert told() == []
    simulator: EpysSimulator = cast(FastAPI, sim_http.app).state.epys
    sim_clock.now += timedelta(hours=2)
    simulator.republished[MARCH] = sim_clock.now  # with the same readings
    _run(session, settings, account, sim_clock, 1)
    assert told() == []
    del simulator.republished[MARCH]
    sim_clock.now = day_start(date(2026, 5, 8)) + timedelta(hours=13)
    _run(session, settings, account, sim_clock, 2)
    about = {"unit": "Demo Supply", "party_id": account.party_id}
    assert told() == [about | {"month": str(MARCH)}]
    at = {"party_id": account.party_id, "period": str(MARCH)}
    answer = client.get("/api/settlement/comparison", params=at).json()
    row = next(row for row in answer["meters"] if row["name"] == "Demo Cold Store")
    assert (row["previous_mwh"], row["approved_mwh"] > 0) == (None, True)
    sim_clock.now += timedelta(days=1)
    assert told() == []


def test_the_month_of_others(
    client: TestClient, account: ConnectorAccount, sign_in: SignIn, session: Session
) -> None:
    party_id = account.party_id
    other = Organization(name="Other", kind=OrganizationKind.SUPPLIER)
    session.add(other)
    session.flush()
    sign_in(Role.VIEWER, other.id)
    at = {"party_id": party_id, "period": str(MARCH)}
    assert client.get("/api/settlement/comparison", params=at).status_code == 404
    assert client.get("/api/settlement/months").json() == {"connected": False, "months": []}


def test_invoices_and_collateral_are_told_in_time(
    client: TestClient,
    session: Session,
    settings: Settings,
    account: ConnectorAccount,
    sim_clock: SimClock,
    sim_http: TestClient,
) -> None:
    def fetch() -> dict[str, int]:
        context = JobContext(
            session=session,
            settings=settings,
            organization_id=account.organization_id,
            day=market_day_period(sim_clock.now)[0],
            now=sim_clock.now,
            backfill=False,
            parameters={"days_back": 5},
        )
        counts = JOB_KINDS["payments"].function(context)
        assert context.error is None
        return counts

    def told() -> list[tuple[str, dict[str, Any]]]:
        found = events.current(session, account.organization_id, sim_clock.now)
        kinds = ("invoice_due", "collateral_short")
        return [(event.kind, event.data) for event in found if event.kind in kinds]

    assert fetch() == {"invoices": 2, "changed": 0}
    assert fetch() == {"invoices": 0, "changed": 0}
    seen = client.get("/api/settlement/payments").json()
    assert seen["connected"] is True
    assert len(seen["collateral"]) == 1
    assert seen["collateral"][0]["missing"] == 0
    [invoice] = [row for row in seen["invoices"] if row["version"] == str(MARCH) == row["period"]]
    assert (invoice["due_on"], invoice["paid"], invoice["total"] < 0) == ("2026-04-16", False, True)
    items = {item["code"]: item["amount"] for item in invoice["items"]}
    assert told() == []

    # the invoice says what the report of the month says
    _run(session, settings, account, sim_clock, 1)
    at = {"party_id": account.party_id, "period": str(MARCH)}
    totals = client.get("/api/settlement/report", params=at).json()["settled"]["totals"]
    assert items["GOP"] == pytest.approx(totals["trade_amount"], abs=0.01)
    assert items["EDT"] == pytest.approx(totals["imbalance_amount"], abs=0.01)

    # three days before
    sim_clock.now = day_start(date(2026, 4, 13)) + timedelta(hours=9)
    due = ("invoice_due", {"unit": "Demo Supply", "day": "2026-04-16"})
    assert due in told()
    simulator: EpysSimulator = cast(FastAPI, sim_http.app).state.epys
    simulator.collateral["required"] = 10_000_001.0
    fetch()
    assert ("collateral_short", {"unit": "Demo Supply"}) in told()
    states = client.get("/api/settlement/payments").json()["collateral"]
    assert [state["missing"] for state in states] == [1]
    simulator.collateral["posted"] = 11_000_000.0

    # paid at noon of the day
    sim_clock.now = day_start(date(2026, 4, 16)) + timedelta(hours=11)
    assert due in told()
    sim_clock.now += timedelta(hours=2)
    simulator_day = JobContext(
        session=session,
        settings=settings,
        organization_id=account.organization_id,
        day=date(2026, 4, 1),
        now=sim_clock.now,
        backfill=True,
        parameters={},
    )
    assert JOB_KINDS["payments"].function(simulator_day)["changed"] >= 1
    assert told() == []


def test_an_error_leaves_the_invoices(
    session: Session,
    settings: Settings,
    account: ConnectorAccount,
    sim_clock: SimClock,
    client: TestClient,
    sign_in: SignIn,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("sim.epys.app.COLLATERAL", "v1/elsewhere")
    context = JobContext(
        session=session,
        settings=settings,
        organization_id=account.organization_id,
        day=market_day_period(sim_clock.now)[0],
        now=sim_clock.now,
        backfill=False,
        parameters={},
    )
    JOB_KINDS["payments"].function(context)
    assert context.error == "connector_refused"
    seen = client.get("/api/settlement/payments").json()
    assert (len(seen["invoices"]) > 0, seen["collateral"]) == (True, [])

    other = Organization(name="Other", kind=OrganizationKind.SUPPLIER)
    session.add(other)
    session.flush()
    sign_in(Role.VIEWER, other.id)
    assert client.get("/api/settlement/payments").json() == {
        "connected": False,
        "parties": {},
        "invoices": [],
        "collateral": [],
    }
