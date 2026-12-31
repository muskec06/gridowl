# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Contract of `OfferGateway`, and what is special about GÖP."""

import json
from collections.abc import Callable
from datetime import date, timedelta
from typing import cast

import httpx2
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from gridowl.conftest import SimClock
from gridowl.connectors.base import (
    ConnectorError,
    OfferGateway,
    OfferPeriod,
    OfferPoint,
    PriceLimits,
    TradingLimit,
    WriteMode,
)
from gridowl.connectors.cas import CasClient
from gridowl.connectors.gop import GopClient, day_text
from gridowl.core.time import day_start
from sim.gop.app import GopSimulator

URL, TICKETS = "http://sim/gop-servis/rest", "http://sim/cas/v1/tickets"
TODAY = date(2026, 4, 10)  # the simulators' clock: 09:00 in Istanbul
DAY = timedelta(days=1)
TOMORROW = TODAY + DAY


def _client(http: httpx2.Client, mode: WriteMode = WriteMode.APPROVE) -> GopClient:
    return GopClient(URL, CasClient(TICKETS, "demo", "demo", http), http, mode, lambda _: None)


@pytest.fixture
def gateway(sim_http: TestClient) -> OfferGateway:
    return _client(sim_http)


def _periods(*lots: int, low: float = 0.0, high: float = 4500.0) -> list[OfferPeriod]:
    """The same quantity at both price levels; the last one for the rest of the day."""
    quantities = [*lots, *[lots[-1]] * (24 - len(lots))]
    return [
        OfferPeriod(period, (OfferPoint(low, n), OfferPoint(high, n)))
        for period, n in enumerate(quantities, start=1)
    ]


def _fails(ask: Callable[[], object]) -> tuple[str, str]:
    with pytest.raises(ConnectorError) as caught:
        ask()
    return caught.value.code, str(caught.value)


def test_what_is_sent_is_what_the_market_holds(gateway: OfferGateway, sim_clock: SimClock) -> None:
    assert gateway.offer(TOMORROW) is None
    assert gateway.history(TOMORROW) == []
    sent = gateway.send_offer(TOMORROW, _periods(12, 0, -7, 15), "t-1")
    assert (sent.day, sent.version, sent.changed_at) == (TOMORROW, 1, sim_clock.now)
    assert list(sent.periods) == _periods(12, 0, -7, 15)
    assert gateway.offer(TOMORROW) == sent
    assert gateway.offer(TOMORROW + DAY) is None


def test_a_new_offer_takes_the_place_of_the_old_one(gateway: OfferGateway) -> None:
    first = gateway.send_offer(TOMORROW, _periods(10), "t-1")
    second = gateway.send_offer(TOMORROW, _periods(11), "t-2")
    assert gateway.offer(TOMORROW) == second
    assert gateway.history(TOMORROW) == [second, first]


def test_a_day_closes_before_it_comes(gateway: OfferGateway, sim_clock: SimClock) -> None:
    assert [gateway.is_open(TODAY + n * DAY) for n in (0, 1, 2, 30)] == [False, True, True, False]
    sim_clock.now = day_start(TODAY) + timedelta(hours=12, minutes=30)
    assert not gateway.is_open(TOMORROW)
    code, said = _fails(lambda: gateway.send_offer(TOMORROW, _periods(10), "t-1"))
    assert (code, said) == ("connector_refused", "Teslim günü teklife kapalı (SIM-7)")
    assert gateway.offer(TOMORROW) is None


def test_limits(gateway: OfferGateway) -> None:
    assert gateway.price_limits(TOMORROW) == PriceLimits(0.0, 4500.0)
    limit = gateway.trading_limit(TOMORROW)
    assert limit == TradingLimit(5000, 2000)
    much = 5000 // 24 + 1
    refused = [_periods(much), _periods(-much), _periods(10, high=3000), _periods(10)[:1] * 2]
    for periods in refused:
        code, _ = _fails(lambda periods=periods: gateway.send_offer(TOMORROW, periods, "t-1"))
        assert code == "connector_refused"
    assert gateway.history(TOMORROW) == []


def test_results_come_after_the_day_has_closed(gateway: OfferGateway, sim_clock: SimClock) -> None:
    gateway.send_offer(TOMORROW, _periods(12, -7), "t-1")
    assert gateway.results(TOMORROW) == []
    sim_clock.now = day_start(TODAY) + timedelta(hours=14)
    found = gateway.results(TOMORROW)
    assert [row.period for row in found] == list(range(1, 25))
    assert [row.lots for row in found[:3]] == [12, -7, -7]
    assert all(0 < row.price < 3400 for row in found)
    assert gateway.results(TOMORROW + DAY) == []


@pytest.mark.parametrize(
    "row",
    [
        {"volume": 1.5},
        {"period": 25},
        {"marketTradePrice": None},
    ],
)
def test_a_result_that_cannot_be_read_is_reported(row: dict[str, object]) -> None:
    good = {"period": 1, "offerType": "HOURLY", "volume": 1, "marketTradePrice": 10}
    key = "optimizationSummaryByOrganizations"
    client, _ = _answering(_json(body={key: [good, {"offerType": "BLOCK"}]}))
    assert len(client.results(TOMORROW)) == 1
    for rows in ([good | row], [good, good]):
        client, _ = _answering(_json(body={key: rows}))
        assert _fails(lambda client=client: client.results(TOMORROW))[0] == "connector_answer"


def test_only_a_mode_that_sends_sends(sim_http: TestClient) -> None:
    reader = GopClient(URL, CasClient(TICKETS, "demo", "demo", sim_http), sim_http)
    code, _ = _fails(lambda: reader.send_offer(TOMORROW, _periods(10), "t-1"))
    assert code == "connector_prepare_only"
    assert reader.history(TOMORROW) == []


def test_a_lost_answer_is_not_sent_again(gateway: OfferGateway, sim_http: TestClient) -> None:
    simulator: GopSimulator = cast(FastAPI, sim_http.app).state.gop
    simulator.lose_next_answer = True
    code, _ = _fails(lambda: gateway.send_offer(TOMORROW, _periods(10), "t-1"))
    assert code == "connector_unknown"
    [held] = gateway.history(TOMORROW)  # it did arrive, once
    assert list(held.periods) == _periods(10)


Answer = Callable[[httpx2.Request], httpx2.Response]


def _answering(answer: Answer) -> tuple[GopClient, list[httpx2.Request]]:
    seen: list[httpx2.Request] = []

    def respond(request: httpx2.Request) -> httpx2.Response:
        if request.url.path.endswith("tickets"):
            return httpx2.Response(201, text="TGT-1")
        if "/tickets/" in request.url.path:
            return httpx2.Response(200, text="ST-1")
        seen.append(request)
        return answer(request)

    return _client(httpx2.Client(transport=httpx2.MockTransport(respond))), seen


def _raises(error: type[httpx2.TransportError]) -> Answer:
    def answer(request: httpx2.Request) -> httpx2.Response:
        raise error("no", request=request)

    return answer


def _says(status: int, text: str = "") -> Answer:
    def answer(_: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(status, text=text)

    return answer


def _json(**body: object) -> Answer:
    frame = {"resultCode": "0", "resultDescription": "OK", "resultType": "SUCCESS"}
    return lambda _: httpx2.Response(200, json=frame | body)


@pytest.mark.parametrize(
    ("answer", "code"),
    [
        (_raises(httpx2.ConnectError), "connector_unreachable"),  # nothing left the house
        (_raises(httpx2.ReadTimeout), "connector_unknown"),
        (_raises(httpx2.RemoteProtocolError), "connector_unknown"),
        (_says(503), "connector_unknown"),
        (_says(200, "<html>"), "connector_unknown"),
        (_json(resultType="SYSTEMERROR", resultCode="9"), "connector_unknown"),
        (_json(body=None), "connector_unknown"),
        (_json(resultType="BUSINESSERROR", resultCode="5"), "connector_refused"),
        (_json(resultType="SECURITYERROR", resultCode="7"), "connector_login"),
        (_says(401), "connector_login"),
        (_says(400), "connector_refused"),
    ],
)
def test_sending_happens_once_whatever_comes_back(answer: Answer, code: str) -> None:
    client, seen = _answering(answer)
    assert _fails(lambda: client.send_offer(TOMORROW, _periods(10), "t-1"))[0] == code
    assert len(seen) == 1


def test_reading_is_tried_again(gateway: OfferGateway) -> None:
    client, seen = _answering(_says(503))
    assert _fails(lambda: client.offer(TOMORROW))[0] == "connector_unreachable"
    assert len(seen) == 3


def _held(**changes: object) -> dict[str, object]:
    detail = {"startPeriod": 1, "duration": 1, "offerPrices": [{"price": 0, "amount": 1}]}
    offer = {
        "deliveryDay": day_text(TOMORROW),
        "offerType": "HOURLY",
        "offerVersion": 1,
        "offerDetails": [detail | changes],
    }
    return {"offers": [offer]}


@pytest.mark.parametrize(
    "body",
    [
        None,
        {},
        _held(duration=2),
        _held(offerPrices=[{"price": 0, "amount": 0.5}]),
        {"offers": cast(list[object], _held()["offers"]) * 2},
    ],
)
def test_an_offer_that_cannot_be_read_is_reported(body: object) -> None:
    client, _ = _answering(_json(body=body))
    assert _fails(lambda: client.offer(TOMORROW))[0] == "connector_answer"
    client, _ = _answering(_json(body={"offers": list[object]()}))
    assert client.offer(TOMORROW) is None


def test_the_message_frame_follows_the_guide() -> None:
    client, seen = _answering(_json(body=True))
    client.is_open(date(2018, 10, 29))
    sent = json.loads(seen[0].content)
    assert sent["body"] == {"deliveryDay": "2018-10-29T00:00:00.000+0300"}
    assert {"key": "application", "value": "gridowl"} in sent["header"]
    assert seen[0].headers["gop-service-ticket"] == "ST-1"
