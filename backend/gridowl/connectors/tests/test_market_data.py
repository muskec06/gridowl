# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Contract of `MarketData`, and what is special about the Transparency platform."""

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta

import httpx2
import pytest
from fastapi.testclient import TestClient

from gridowl.conftest import SimClock
from gridowl.connectors.base import ConnectorError, MarketData, SystemDirection
from gridowl.connectors.cas import CasClient
from gridowl.connectors.service import market_data
from gridowl.connectors.transparency import TransparencyClient
from gridowl.core.time import day_hours, day_start
from gridowl.settings import Settings

HOUR, DAY = timedelta(hours=1), timedelta(days=1)
URL = "http://sim/transparency/electricity-service"
TICKETS = "http://sim/cas/v1/tickets"
TODAY = date(2026, 4, 10)  # the simulators' clock: 09:00 in Istanbul


@pytest.fixture
def source(sim_http: TestClient) -> MarketData:
    return TransparencyClient(URL, CasClient(TICKETS, "demo", "demo", sim_http), sim_http)


def test_the_price_of_tomorrow_is_provisional_at_first(
    source: MarketData, sim_clock: SimClock
) -> None:
    tomorrow = TODAY + DAY
    assert source.day_ahead_prices(tomorrow, tomorrow) == []
    sim_clock.now = day_start(TODAY) + timedelta(hours=13, minutes=40)
    prices = source.day_ahead_prices(TODAY, tomorrow)
    assert [price.start for price in prices] == day_hours(TODAY) + day_hours(tomorrow)
    assert [price.final for price in prices] == [True] * 24 + [False] * 24
    sim_clock.now += HOUR
    assert all(price.final for price in source.day_ahead_prices(TODAY, tomorrow))


def test_a_long_range_comes_whole(source: MarketData) -> None:
    first = date(2025, 12, 1)
    prices = source.day_ahead_prices(first, TODAY)
    days = (TODAY - first).days + 1
    assert [price.start for price in prices] == [
        day_start(first) + n * HOUR for n in range(days * 24)
    ]
    assert all(0 <= price.value < 10_000 for price in prices)


def test_balancing_values_come_hours_later(source: MarketData) -> None:
    prices = source.system_marginal_prices(TODAY - DAY, TODAY)
    directions = source.system_directions(TODAY - DAY, TODAY)
    # 09:00 local: the hour that ended at 05:00 is out
    assert prices[-1].start == day_start(TODAY) + 4 * HOUR
    assert [hour.start for hour in directions] == [price.start for price in prices]
    assert {hour.direction for hour in directions} >= {
        SystemDirection.DEFICIT,
        SystemDirection.SURPLUS,
    }


def test_a_ticket_that_has_run_out_is_renewed(source: MarketData, sim_clock: SimClock) -> None:
    assert source.day_ahead_prices(TODAY, TODAY)
    sim_clock.now += timedelta(hours=3)
    assert source.day_ahead_prices(TODAY, TODAY)


def test_a_wrong_password(sim_http: TestClient) -> None:
    with pytest.raises(ConnectorError) as caught:
        TransparencyClient(
            URL, CasClient(TICKETS, "demo", "no", sim_http), sim_http
        ).day_ahead_prices(TODAY, TODAY)
    assert caught.value.code == "connector_login"


def test_only_allowed_hosts(settings: Settings) -> None:
    other = settings.model_copy(update={"transparency_ticket_url": "http://elsewhere/tickets"})
    with pytest.raises(ConnectorError) as caught, market_data(other):
        pass
    assert caught.value.code == "connector_host"


def _answering(body: object) -> TransparencyClient:
    def answer(request: httpx2.Request) -> httpx2.Response:
        if request.url.path.endswith("tickets"):
            return httpx2.Response(201, text="TGT-1")
        return httpx2.Response(200, json=body)

    http = httpx2.Client(transport=httpx2.MockTransport(answer))
    return TransparencyClient(URL, CasClient(TICKETS, "u", "p", http), http)


def _row(**fields: object) -> dict[str, object]:
    return {"items": [{"date": "2026-04-10T00:00:00+03:00", **fields}]}


Ask = Callable[[TransparencyClient], object]


def _ptf(client: TransparencyClient) -> object:
    return client.day_ahead_prices(TODAY, TODAY)


def _direction(client: TransparencyClient) -> object:
    return client.system_directions(TODAY, TODAY)


@pytest.mark.parametrize(
    ("body", "ask"),
    [
        ({}, _ptf),
        ([], _ptf),
        (_row(), _ptf),
        (_row(price="much"), _ptf),
        ({"items": [{"date": "2026-04-10T00:00:00", "price": 1}]}, _ptf),
        ({**_row(price=1.0), "page": {"total": 24}}, _ptf),
        ({"items": _row(price=1.0)["items"] * 2}, _ptf),  # type: ignore[operator]
        (_row(systemDirection="sideways"), _direction),
    ],
)
def test_an_unexpected_answer_is_reported(body: object, ask: Ask) -> None:
    with pytest.raises(ConnectorError) as caught:
        ask(_answering(body))
    assert caught.value.code == "connector_answer"


def test_the_hour_may_stand_beside_the_day() -> None:
    [price] = _answering(_row(hour="13:00", price=5.0)).day_ahead_prices(TODAY, TODAY)
    assert price.start == datetime(2026, 4, 10, 10, tzinfo=UTC)
