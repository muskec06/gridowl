# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Contract of `SettlementSource`; so far only the simulator can run it."""

from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Any, cast

import httpx2
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from gridowl.conftest import SimClock
from gridowl.connectors import epys
from gridowl.connectors.base import ConnectorError, SettlementSource, SettlementVersion
from gridowl.connectors.cas import CasClient, TicketStore
from gridowl.connectors.epys import EpysClient
from gridowl.core.time import day_start
from sim.demo.consumption import consumption
from sim.epys.app import GAP, HIGHER, UNREAD, EpysSimulator, meter_code

MARCH, APRIL = date(2026, 3, 1), date(2026, 4, 1)
FIRST_OUT = day_start(date(2026, 4, 8)) + timedelta(hours=12)
SECOND_OUT = day_start(date(2026, 5, 8)) + timedelta(hours=12)


def _client(http: httpx2.Client) -> EpysClient:
    cas = CasClient(
        "http://sim/cas/v1/tickets", "demo", "demo", http, TicketStore(), lambda _: None
    )
    return EpysClient("http://sim/epys/", cas)


@pytest.fixture
def source(sim_http: TestClient) -> SettlementSource:
    return _client(sim_http)


def test_versions_of_a_month(source: SettlementSource, sim_clock: SimClock) -> None:
    sim_clock.now = FIRST_OUT - timedelta(minutes=1)
    assert source.versions(MARCH) == []
    sim_clock.now = FIRST_OUT
    first = SettlementVersion(MARCH, MARCH, FIRST_OUT)
    assert source.versions(MARCH) == [first]
    sim_clock.now = SECOND_OUT
    assert source.versions(MARCH) == [first, SettlementVersion(MARCH, APRIL, SECOND_OUT)]


def test_approved_readings(
    source: SettlementSource, sim_clock: SimClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(epys, "PAGE", 2000)  # three pages
    sim_clock.now = SECOND_OUT
    first, second = source.versions(MARCH)
    meters = {meter.code: meter for meter in source.approved_meters(first)}
    assert [code for code, meter in meters.items() if not meter.read] == [meter_code(UNREAD)]
    assert meters[meter_code(UNREAD)].hours == []
    assert len(meters[meter_code(GAP)].hours) == 30 * 24
    start = day_start(MARCH)
    hours = meters[meter_code(HIGHER)].hours
    assert [hour.start for hour in hours] == [start + timedelta(hours=n) for n in range(31 * 24)]
    own = consumption(HIGHER, start, start + timedelta(hours=1))["consumption_kwh"].iloc[0] / 1000
    assert hours[0].consumption_mwh == pytest.approx(own, abs=1e-6)
    assert hours[0].settled_consumption_mwh == pytest.approx(own * 1.01, abs=1e-6)
    assert hours[0].generation_mwh == 0
    river = meters[meter_code("80000001")].hours
    assert 0 < river[0].settled_generation_mwh < river[0].generation_mwh
    corrected = {meter.code: meter for meter in source.approved_meters(second)}
    assert len(corrected[meter_code(UNREAD)].hours) == 31 * 24


def test_a_ticket_that_ended_is_replaced(
    source: SettlementSource, sim_clock: SimClock, sim_http: TestClient
) -> None:
    sim_clock.now = FIRST_OUT
    assert len(source.versions(MARCH)) == 1
    sim_clock.now += timedelta(hours=3)  # the client's own clock did not move
    assert len(source.versions(MARCH)) == 1
    simulator: EpysSimulator = cast(FastAPI, sim_http.app).state.epys
    assert simulator.requests == [epys.VERSIONS] * 2


HOUR: dict[str, Any] = {
    "meterEic": "M",
    "date": "2026-03-01T00:00:00+03:00",
    "withdrawal": 1,
    "supply": 0,
    "withdrawalWithLoss": 1.01,
    "supplyWithLoss": 0,
}


def _fixed(
    meters: list[dict[str, Any]], readings: list[dict[str, Any]], total: int | None = None
) -> EpysClient:
    """A service with these answers."""

    def answer(request: httpx2.Request) -> httpx2.Response:
        if "/cas/" in request.url.path:
            return httpx2.Response(201, text="TGT-1")
        rows = meters if request.url.path.endswith(epys.METERS) else readings
        page = {"total": len(rows) if total is None else total}
        return httpx2.Response(200, json={"items": rows, "page": page})

    return _client(httpx2.Client(transport=httpx2.MockTransport(answer)))


def _code(ask: Callable[[], object]) -> str:
    with pytest.raises(ConnectorError) as caught:
        ask()
    return caught.value.code


@pytest.mark.parametrize(
    "change",
    [
        {"withdrawal": None},
        {"withdrawal": "1"},
        {"supply": -0.1},
        {"meterEic": "another"},
        {"date": "2026-04-01T00:00:00+03:00"},
        {"date": "2026-03-01T00:30:00+03:00"},
        {"date": "2026-03-01T00:00:00"},
        {"date": None},
    ],
)
def test_readings_that_cannot_be_right(change: dict[str, Any]) -> None:
    version = SettlementVersion(MARCH, MARCH, FIRST_OUT)
    meter = {"meterEic": "M", "read": True}
    good = _fixed([meter], [HOUR]).approved_meters(version)
    assert good[0].hours[0].start == datetime.fromisoformat(HOUR["date"])
    for client in (
        _fixed([meter], [HOUR | change]),
        _fixed([meter], [HOUR, HOUR]),
        _fixed([meter, meter], []),
        _fixed([meter | {"read": "no"}], []),
    ):
        assert _code(lambda client=client: client.approved_meters(version)) == "connector_answer"


def test_a_part_of_the_rows_is_refused() -> None:
    rows = [{"period": epys.month_text(MARCH), "version": epys.month_text(MARCH)}]
    assert _code(lambda: _fixed([], rows).versions(MARCH)) == "connector_answer"  # no moment
    rows[0]["publishedAt"] = FIRST_OUT.isoformat()
    assert len(_fixed([], rows).versions(MARCH)) == 1
    assert _code(lambda: _fixed([], rows, total=0).versions(MARCH)) == "connector_answer"
    assert _code(lambda: _fixed([], [], total=1).versions(MARCH)) == "connector_answer"
    assert _code(lambda: _fixed([], rows).versions(APRIL)) == "connector_answer"
