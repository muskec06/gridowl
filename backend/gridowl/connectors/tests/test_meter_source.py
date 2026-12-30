# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Contract of `MeterSource`. Every implementation runs the same tests against its simulator."""

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta

import httpx2
import pytest
from fastapi.testclient import TestClient

from gridowl.conftest import SimClock
from gridowl.connectors.aril import ArilClient
from gridowl.connectors.base import ConnectorError, MeterSource, ReadingQuality
from gridowl.core.time import day_start
from sim.aril.app import PASSWORD, USER
from sim.demo import consumption, generation

SOLAR = generation.SOLAR.plant_id
SHOP = consumption.METERS[2].meter_id


@pytest.fixture(params=["aril"])
def source(sim_http: TestClient) -> MeterSource:
    return ArilClient("http://sim/portal-b", USER, PASSWORD, sim_http)


def test_meters_are_listed(source: MeterSource) -> None:
    meters = {m.external_id: m for m in source.meters()}
    assert meters.keys() == {SOLAR, SHOP}
    assert meters[SOLAR].is_plant
    assert not meters[SHOP].is_plant
    last = meters[SOLAR].last_reading_at
    assert last is not None
    assert last.tzinfo is not None


def test_readings_are_the_hours_of_the_range(source: MeterSource) -> None:
    start = day_start(date(2026, 1, 30))
    end = day_start(date(2026, 2, 3))  # over a month end
    readings = source.readings(SOLAR, start, end)
    assert [r.start for r in readings] == [start + timedelta(hours=i) for i in range(96)]
    expected = generation.generation(SOLAR, start, end)["generation_kwh"] / 1000
    assert [r.generation_mwh for r in readings] == pytest.approx(expected.tolist())


def test_hours_that_have_not_arrived_are_left_out(source: MeterSource) -> None:
    now = datetime(2026, 4, 10, 6, tzinfo=UTC)
    readings = source.readings(SOLAR, now - timedelta(days=1), now + timedelta(days=1))
    assert readings[-1].start < now - timedelta(hours=1)
    assert source.readings(SOLAR, now + timedelta(days=1), now + timedelta(days=2)) == []


def test_estimated_hours_are_marked(source: MeterSource) -> None:
    readings = source.readings(SOLAR, day_start(date(2025, 1, 1)), day_start(date(2026, 1, 1)))
    kinds = {r.quality for r in readings}
    assert kinds == {ReadingQuality.MEASURED, ReadingQuality.ESTIMATED}


def test_an_unknown_meter_is_refused(source: MeterSource) -> None:
    now = datetime(2026, 4, 10, 6, tzinfo=UTC)
    with pytest.raises(ConnectorError) as caught:
        source.readings("1", now, now + timedelta(hours=1))
    assert caught.value.code == "connector_refused"


# --- Aril only ---


def test_an_expired_token_is_renewed(sim_http: TestClient, sim_clock: SimClock) -> None:
    client = ArilClient("http://sim/portal-b", USER, PASSWORD, sim_http)
    client.meters()
    sim_clock.now += timedelta(hours=1)
    assert len(client.meters()) == 2


def test_wrong_password(sim_http: TestClient) -> None:
    with pytest.raises(ConnectorError) as caught:
        ArilClient("http://sim/portal-b", USER, "wrong", sim_http).meters()
    assert caught.value.code == "connector_login"


def _fake(handler: Callable[[httpx2.Request], httpx2.Response]) -> tuple[ArilClient, list[float]]:
    waits: list[float] = []
    http = httpx2.Client(transport=httpx2.MockTransport(handler))
    return ArilClient("http://sim", "u", "p", http, waits.append), waits


def test_server_errors_are_tried_again() -> None:
    answers = iter([500, 503, 201])

    def handler(request: httpx2.Request) -> httpx2.Response:
        if request.method == "PUT":
            return httpx2.Response(next(answers), text="token")
        assert request.headers["aril-service-token"] == "token"
        return httpx2.Response(200, json={"ResultList": []})

    client, waits = _fake(handler)
    assert client.meters() == []
    assert waits == [1.0, 4.0]


def test_a_silent_portal_is_unreachable() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectTimeout("no answer", request=request)

    with pytest.raises(ConnectorError) as caught:
        _fake(handler)[0].meters()
    assert caught.value.code == "connector_unreachable"


@pytest.mark.parametrize("body", [{}, {"ResultList": None}, {"ResultList": [{"Title": "x"}]}, []])
def test_an_unexpected_answer_is_reported(body: object) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        if request.method == "PUT":
            return httpx2.Response(201, json="token")
        return httpx2.Response(200, json=body)

    with pytest.raises(ConnectorError) as caught:
        _fake(handler)[0].meters()
    assert caught.value.code == "connector_answer"
