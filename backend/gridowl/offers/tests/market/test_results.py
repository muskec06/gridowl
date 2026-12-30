# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn, SimClock
from gridowl.connectors.base import MarketPrice
from gridowl.core.models import Role, User
from gridowl.core.time import day_hours, day_start
from gridowl.forecast.models import ForecastRun, ForecastValue, Method
from gridowl.job_kinds import JOB_KINDS
from gridowl.jobs.registry import JobContext
from gridowl.market import service as market
from gridowl.market.models import Series
from gridowl.metering.models import Direction, Party
from gridowl.offers.models import OfferResult
from gridowl.offers.tests.market.conftest import Approve, Desk, account_body
from gridowl.settings import Settings
from sim.demo.market import market as demo_prices
from sim.gop.app import GopSimulator

HOUR = timedelta(hours=1)


def _run(
    session: Session, user: User, settings: Settings, clock: SimClock, **parameters: Any
) -> tuple[JobContext, dict[str, int]]:
    context = JobContext(
        session=session,
        settings=settings,
        organization_id=user.organization_id,
        day=clock.now.date(),
        now=clock.now,
        backfill=False,
        parameters=parameters,
    )
    return context, JOB_KINDS["offer-results"].function(context)


def _result(client: TestClient, desk: Desk) -> dict[str, Any]:
    answer = client.get("/api/market-offer/result", params=desk.at)
    assert answer.status_code == 200, answer.text
    return answer.json()


@pytest.fixture
def sent(desk: Desk, approve: Approve, clock: SimClock) -> date:
    """An offer of 15 lots net that the market took; now it is 14:00 and matched."""
    approve(20)
    approve(5, "B", Direction.GENERATION)
    assert desk.send()["last"]["state"] == "confirmed"
    clock.now = day_start(clock.now.date()) + 14 * HOUR
    return date.fromisoformat(desk.day)


def test_the_result_beside_offer_and_forecast(
    client: TestClient,
    session: Session,
    user: User,
    settings: Settings,
    clock: SimClock,
    desk: Desk,
    sent: date,
    sign_in: SignIn,
) -> None:
    assert _result(client, desk) == {"participant": "Demo Supply", "connected": True, "hours": []}
    run = ForecastRun(
        organization_id=user.organization_id,
        settlement_unit_id=desk.at["settlement_unit_id"],
        day=sent,
        issued_at=clock.now,
        method=Method.MODEL,
        input_hash="0" * 64,
        known_until=clock.now,
        filled_share=0,
        correction=1,
        values=[ForecastValue(hour=h, mwh=2.1, uncorrected_mwh=2.1) for h in day_hours(sent)],
    )
    session.add(run)
    session.commit()
    context, counts = _run(session, user, settings, clock)
    assert (context.error, counts) == (None, {"new": 24, "changed": 0})
    assert _run(session, user, settings, clock)[1] == {"new": 0, "changed": 0}

    prices = demo_prices(day_start(sent), day_start(sent) + 24 * HOUR)["ptf"].to_list()
    hours = _result(client, desk)["hours"]
    assert [hour["price"] for hour in hours] == prices
    assert {(hour["offered_lots"], hour["lots"]) for hour in hours} == {(15, 15)}
    assert {hour["forecast_mwh"] for hour in hours} == {2.1}
    assert hours[3]["amount"] == pytest.approx(1.5 * prices[3])
    assert hours[3]["published_price"] is None
    assert not hours[3]["price_differs"]

    sign_in(Role.VIEWER)  # may look
    assert len(_result(client, desk)["hours"]) == 24


def test_a_partly_matched_offer_and_its_correction(
    client: TestClient,
    session: Session,
    user: User,
    settings: Settings,
    clock: SimClock,
    desk: Desk,
    sent: date,
    simulator: GopSimulator,
) -> None:
    simulator.matched_share = 0.5
    _run(session, user, settings, clock)
    [first, *_] = _result(client, desk)["hours"]
    assert (first["offered_lots"], first["lots"]) == (15, 7)
    simulator.matched_share = 1.0
    clock.now += HOUR
    assert _run(session, user, settings, clock)[1] == {"new": 0, "changed": 24}
    assert _result(client, desk)["hours"][0]["lots"] == 15
    query = select(OfferResult).where(OfferResult.hour == day_start(sent))
    versions = session.scalars(query.order_by(OfferResult.version))
    assert [(row.version, row.lots, row.current) for row in versions] == [
        (1, 7, False),
        (2, 15, True),
    ]


def test_the_price_is_held_against_the_published_one(
    client: TestClient,
    session: Session,
    user: User,
    settings: Settings,
    clock: SimClock,
    desk: Desk,
    sent: date,
    simulator: GopSimulator,
) -> None:
    hours = day_hours(sent)
    prices = demo_prices(day_start(sent), day_start(sent) + 24 * HOUR)["ptf"].to_list()
    published = [MarketPrice(h, p, True) for h, p in zip(hours, prices, strict=True)]
    published[1] = MarketPrice(hours[1], prices[1], False)  # not final: no reason to worry
    market.store(session, Series.PTF, published, clock.now)
    _run(session, user, settings, clock)
    assert not any(hour["price_differs"] for hour in _result(client, desk)["hours"])
    simulator.price_slip = 0.01
    _run(session, user, settings, clock)
    differs = [hour["price_differs"] for hour in _result(client, desk)["hours"]]
    assert differs == [True, False, *[True] * 22]


def test_trouble_with_the_market_fails_the_run(
    client: TestClient,
    session: Session,
    user: User,
    settings: Settings,
    clock: SimClock,
    sent: date,
    account: int,
    party: Party,
) -> None:
    url = f"/api/connector-accounts/{account}"
    client.put(url, json=account_body(party_id=party.id, password="wrong"))
    context, counts = _run(session, user, settings, clock)
    assert (context.error, counts["new"]) == ("connector_login", 0)
    client.put(url, json=account_body(party_id=party.id, enabled=False))
    context, _ = _run(session, user, settings, clock)
    assert context.error is None
    assert "no participant" in context.lines[0]
