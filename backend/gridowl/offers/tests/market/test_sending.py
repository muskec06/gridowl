# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import date, timedelta
from threading import Barrier, Thread
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn, SimClock
from gridowl.connectors.base import OfferPeriod, OfferPoint, WriteMode
from gridowl.connectors.cas import CasClient
from gridowl.connectors.gop import GopClient
from gridowl.core.models import AuditLog, Organization, OrganizationKind, Role, User
from gridowl.core.time import day_start
from gridowl.metering.models import Direction, Party, PortfolioMembership
from gridowl.notify import events
from gridowl.offers import sending
from gridowl.offers.tests.market.conftest import GOP, Approve, Desk, account_body, add_unit
from sim.gop.app import GopSimulator


def _versions(simulator: GopSimulator) -> int:
    return sum(len(kept) for kept in simulator.offers.values())


def test_the_units_go_out_as_one_offer(
    desk: Desk, approve: Approve, simulator: GopSimulator, session: Session, party: Party
) -> None:
    approve(20)
    approve(5, "B", Direction.GENERATION)
    add_unit(session, party, "C", Direction.CONSUMPTION)
    seen = desk.look()
    assert [(p["unit"], p["version"], p["lots"]) for p in seen["parts"]] == [
        ("A", 1, 480),
        ("B", 1, -120),
    ]
    assert (seen["lacking"], seen["lots"], seen["held"]) == (["C"], [15] * 24, None)
    assert (seen["problems"], seen["buy_limit"], seen["sell_limit"]) == ([], 5000, 2000)

    last = desk.send()["last"]
    assert (last["state"], last["market_version"], last["lots"]) == ("confirmed", 1, [15] * 24)
    assert last["started_by"] == "Demo admin"
    seen = desk.look()
    assert (seen["held"]["lots"], seen["problems"]) == ([15] * 24, ["send_same"])

    query = select(AuditLog).where(AuditLog.object_type == "offer_sending").order_by(AuditLog.id)
    [sent, result] = session.scalars(query)
    assert (sent.action, result.action) == ("send", "result")
    assert sent.user_id
    assert sent.after
    assert result.after
    assert sent.after["lots"] == [15] * 24
    assert sent.after["transaction"] == last["transaction"]
    assert result.after["state"] == "confirmed"


def test_a_click_too_many(desk: Desk, approve: Approve, simulator: GopSimulator) -> None:
    approve(20)
    body = desk.body()
    assert desk.send(body)["last"]["state"] == "confirmed"
    assert desk.send(body)["code"] == "send_same"
    assert desk.last()  # and the refusal leaves the result in place
    assert _versions(simulator) == 1


def test_two_at_the_same_moment(
    desk: Desk, approve: Approve, simulator: GopSimulator, monkeypatch: pytest.MonkeyPatch
) -> None:
    approve(20)
    body = desk.body()
    barrier, claim = Barrier(2, timeout=20), sending.plan

    def together(*args: Any) -> sending.Plan:
        found = claim(*args)
        barrier.wait()
        return found

    monkeypatch.setattr(sending, "plan", together)
    answers: list[dict[str, Any]] = []
    threads = [Thread(target=lambda: answers.append(desk.send(body))) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    codes = {answer.get("code") for answer in answers}
    assert codes in ({None, "send_open"}, {None, "send_same"})
    assert _versions(simulator) == 1


def test_what_was_seen_is_what_is_sent(
    desk: Desk, approve: Approve, simulator: GopSimulator
) -> None:
    assert desk.send(desk.body())["code"] == "send_nothing"
    approve(20)
    body = desk.body()
    assert desk.send(body | {"total_lots": 48})["code"] == "send_total"
    assert desk.send(body | {"market_version": 3})["code"] == "send_changed"
    approve(21)
    assert desk.send(body)["code"] == "send_changed"
    assert (_versions(simulator), desk.last()) == (0, None)


def test_what_the_market_would_not_take(
    desk: Desk, approve: Approve, simulator: GopSimulator, clock: SimClock
) -> None:
    approve(20, top=100)
    assert desk.look()["problems"] == ["send_prices"]
    assert desk.send()["code"] == "send_prices"
    approve(300)
    approve(1, "B", top=3000)  # does not agree with the other
    assert (desk.look()["min_price"], desk.look()["problems"]) == (
        None,
        ["send_prices", "send_limit"],
    )
    assert desk.send()["code"] == "send_prices"
    approve(1, "B")
    assert desk.send()["code"] == "send_limit"
    approve(20)
    clock.now = day_start(clock.now.date()) + timedelta(hours=13)
    assert desk.look()["problems"] == ["send_closed"]
    assert desk.send()["code"] == "send_closed"
    assert (_versions(simulator), desk.last()) == (0, None)


def test_a_lost_answer_is_looked_up(desk: Desk, approve: Approve, simulator: GopSimulator) -> None:
    approve(20)
    simulator.lose_next_answer = True
    assert desk.send()["last"]["state"] == "confirmed"
    assert _versions(simulator) == 1


def test_an_unknown_outcome_stops_everything_until_the_market_is_read(
    desk: Desk,
    approve: Approve,
    simulator: GopSimulator,
    clock: SimClock,
    session: Session,
    user: User,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    approve(20)
    simulator.drop_next_offer = True  # neither the offer nor an answer arrives
    last = desk.send()["last"]
    assert (last["state"], last["error"]) == ("unknown", "connector_unknown")
    assert desk.look()["problems"] == ["send_open"]
    assert desk.send()["code"] == "send_open"
    [event] = [
        found
        for found in events.current(session, user.organization_id, clock.now)
        if found.kind == "send_trouble"
    ]
    assert event.data == {"day": desk.day}

    assert desk.check()["last"]["state"] == "unknown"  # it may still come in
    clock.now += timedelta(minutes=2)
    last = desk.check()["last"]
    assert (last["state"], last["error"]) == ("failed", "send_not_arrived")
    assert desk.send()["last"]["state"] == "confirmed"
    assert _versions(simulator) == 1
    assert sending.trouble(session, user.organization_id, clock.now.date(), clock.now) == []


def test_a_program_that_ended_while_sending(
    desk: Desk,
    approve: Approve,
    simulator: GopSimulator,
    clock: SimClock,
    monkeypatch: pytest.MonkeyPatch,
    session: Session,
) -> None:
    approve(20)
    body = desk.body()

    def nothing(*_: Any, **__: Any) -> None:
        return None

    with monkeypatch.context() as patch:
        patch.setattr(sending.outbox, "transmit", nothing)
        assert desk.send(body)["last"]["state"] == "sending"
    assert desk.check()["code"] == "send_running"
    clock.now += timedelta(minutes=11)
    assert (desk.last() or {})["state"] == "unknown"
    assert desk.send(body)["code"] == "send_open"
    assert desk.check()["last"]["state"] == "failed"


def test_the_market_refuses(
    desk: Desk, approve: Approve, monkeypatch: pytest.MonkeyPatch, simulator: GopSimulator
) -> None:
    approve(20)
    simulator.refuse_next_offer = True
    last = desk.send()["last"]
    assert (last["state"], last["error"]) == ("failed", "connector_refused")
    assert last["message"] == "Teklif kabul edilmedi (SIM-8)"
    assert desk.send()["last"]["state"] == "confirmed"


def test_an_offer_typed_at_the_market_is_noticed(
    desk: Desk, approve: Approve, simulator: GopSimulator, sim_http: TestClient
) -> None:
    def type_in(lots: int) -> None:
        cas = CasClient("http://sim/cas/v1/tickets", "demo", "demo", sim_http)
        points = (OfferPoint(0.0, lots), OfferPoint(4500.0, lots))
        periods = [OfferPeriod(n, points) for n in range(1, 25)]
        day = approve(20).day
        GopClient(GOP, cas, sim_http, WriteMode.APPROVE).send_offer(day, periods, "by hand")

    assert desk.check()["last"] is None
    type_in(20)
    found = desk.check()["last"]
    assert (found["state"], found["transaction"]) == ("confirmed", None)
    type_in(7)
    assert desk.check()["last"]["state"] == "different"


def test_who_may_send(
    client: TestClient, desk: Desk, approve: Approve, account: int, party: Party, sign_in: SignIn
) -> None:
    approve(20)
    body = desk.body()
    refused = client.put(
        f"/api/connector-accounts/{account}", json=account_body(party_id=party.id, mode="auto")
    )
    assert refused.status_code == 422
    client.put(
        f"/api/connector-accounts/{account}", json=account_body(party_id=party.id, mode="prepare")
    )
    assert desk.send(body)["code"] == "connector_prepare_only"
    client.put(f"/api/connector-accounts/{account}", json=account_body(party_id=party.id))
    sign_in(Role.VIEWER)
    for path, data in (("send", body), ("check", desk.at)):
        assert client.post(f"/api/market-offer/{path}", json=data).status_code == 403
    assert client.get("/api/market-offer/preview", params=desk.at).status_code == 403
    assert desk.last() is None


def test_participants_do_not_mix(
    client: TestClient, session: Session, party: Party, desk: Desk, approve: Approve
) -> None:
    """The units of another one stay out of the offer, unless it acts for them."""
    approve(20)
    other = Party(organization_id=party.organization_id, name="Demo Generation")
    session.add(other)
    session.commit()
    plant = add_unit(session, other, "P", Direction.GENERATION)
    approve(5, "P")
    assert desk.look()["lots"] == [20] * 24
    elsewhere = Desk(client, plant, desk.day)
    assert client.get("/api/market-offer", params=elsewhere.at).json() == {
        "participant": "Demo Generation",
        "mode": None,
        "last": None,
    }
    assert elsewhere.check()["code"] == "no_market"
    member = PortfolioMembership(
        organization_id=party.organization_id,
        settlement_unit_id=plant.id,
        acting_party_id=party.id,
        valid_from=date.fromisoformat(desk.day),
    )
    session.add(member)
    session.commit()
    assert desk.look()["lots"] == [15] * 24


def test_today_waits_for_the_market(client: TestClient, desk: Desk, approve: Approve) -> None:
    def step() -> tuple[str, bool]:
        [unit] = client.get("/api/today", params={"day": desk.day}).json()
        return unit["steps"][4]["step"], unit["steps"][4]["done"]

    approve(20)
    assert step() == ("sent", False)
    desk.send()
    assert step() == ("sent", True)
    approve(21)
    assert step() == ("sent", False)


def test_another_organization_sees_nothing(
    client: TestClient, desk: Desk, approve: Approve, session: Session, sign_in: SignIn
) -> None:
    approve(20)
    body = desk.body()
    other = Organization(name="Other", kind=OrganizationKind.SUPPLIER)
    session.add(other)
    session.commit()
    sign_in(Role.OPERATOR, other.id)
    assert client.get("/api/market-offer", params=desk.at).status_code == 404
    assert desk.send(body)["code"] == "not_found"
