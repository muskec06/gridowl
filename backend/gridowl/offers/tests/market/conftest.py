# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""A participant with a connection to the simulated market, and approved offers."""

from collections.abc import Callable
from datetime import timedelta
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn, SimClock
from gridowl.core.models import Role, User
from gridowl.core.time import day_hours
from gridowl.metering.models import Direction, Party, SettlementUnit
from gridowl.offers import api, sending, sending_api, service
from gridowl.offers.models import Offer, OfferHour, OfferSource, OfferState
from sim.gop.app import GopSimulator

GOP = "http://sim/gop-servis/rest"
CLOCKED = (api, service, sending, sending_api)


@pytest.fixture
def user(sign_in: SignIn) -> User:
    return sign_in(Role.ADMIN)


@pytest.fixture(autouse=True)
def clock(sim_clock: SimClock, sim_http: TestClient, monkeypatch: pytest.MonkeyPatch) -> SimClock:
    for module in CLOCKED:
        monkeypatch.setattr(module, "utc_now", sim_clock)
    return sim_clock


@pytest.fixture
def simulator(sim_http: TestClient) -> GopSimulator:
    return cast(FastAPI, sim_http.app).state.gop


def account_body(**change: Any) -> dict[str, Any]:
    return {
        "name": "Demo market",
        "kind": "gop",
        "base_url": GOP,
        "user_name": "demo",
        "password": "demo",
        "mode": "approve",
    } | change


@pytest.fixture
def party(session: Session, user: User) -> Party:
    row = Party(organization_id=user.organization_id, name="Demo Supply")
    session.add(row)
    session.commit()
    return row


@pytest.fixture
def account(client: TestClient, party: Party) -> int:
    answer = client.post("/api/connector-accounts", json=account_body(party_id=party.id))
    assert answer.status_code == 201, answer.text
    return answer.json()["id"]


Approve = Callable[..., Offer]


def add_unit(session: Session, party: Party, name: str, direction: Direction) -> SettlementUnit:
    row = SettlementUnit(
        organization_id=party.organization_id, party_id=party.id, name=name, direction=direction
    )
    session.add(row)
    session.commit()
    return row


@pytest.fixture
def approve(session: Session, user: User, party: Party, sim_clock: SimClock) -> Approve:
    """An approved offer of tomorrow with the same quantity in every hour."""
    day = sim_clock.now.date() + timedelta(days=1)

    def make(
        lots: int, unit: str = "A", direction: Direction = Direction.CONSUMPTION, top: float = 3400
    ) -> Offer:
        query = select(SettlementUnit).where(SettlementUnit.name == unit)
        row = session.scalar(query) or add_unit(session, party, unit, direction)
        older = service.offers_of(session, row, day)
        for offer in older:
            offer.state = OfferState.CANCELLED
        session.flush()
        offer = Offer(
            organization_id=user.organization_id,
            settlement_unit_id=row.id,
            day=day,
            version=len(older) + 1,
            state=OfferState.APPROVED,
            source=OfferSource.MANUAL,
            approved_by_id=user.id,
            approved_at=sim_clock.now,
            min_price=0.0,
            max_price=top,
            hours=[OfferHour(hour=hour, lots=lots) for hour in day_hours(day)],
        )
        session.add(offer)
        session.commit()
        return offer

    return make


class Desk:
    """The three things a person does on the page."""

    def __init__(self, client: TestClient, unit: SettlementUnit, day: str) -> None:
        self.client, self.day = client, day
        self.at = {"settlement_unit_id": unit.id, "day": day}

    def look(self) -> dict[str, Any]:
        answer = self.client.get("/api/market-offer/preview", params=self.at)
        assert answer.status_code == 200, answer.text
        return answer.json()

    def body(self, **change: Any) -> dict[str, Any]:
        seen = self.look()
        return (
            {
                "offer_ids": [part["offer_id"] for part in seen["parts"]],
                "market_version": seen["held"]["version"] if seen["held"] else None,
                "total_lots": sum(seen["lots"]),
            }
            | self.at
            | change
        )

    def send(self, body: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.client.post("/api/market-offer/send", json=body or self.body()).json()

    def check(self) -> dict[str, Any]:
        return self.client.post("/api/market-offer/check", json=self.at).json()

    def last(self) -> dict[str, Any] | None:
        return self.client.get("/api/market-offer", params=self.at).json()["last"]


@pytest.fixture
def desk(
    client: TestClient, account: int, party: Party, session: Session, sim_clock: SimClock
) -> Desk:
    """At the page of unit A."""
    unit = add_unit(session, party, "A", Direction.CONSUMPTION)
    return Desk(client, unit, str(sim_clock.now.date() + timedelta(days=1)))
