# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Signing in to EPİAŞ against the simulator."""

import logging
from collections.abc import Callable
from datetime import date, timedelta

import httpx2
import pytest
from fastapi.testclient import TestClient

from gridowl.conftest import SimClock
from gridowl.connectors import service
from gridowl.connectors.base import ConnectorError
from gridowl.connectors.cas import CasClient, TicketStore
from gridowl.settings import Settings
from sim.cas.app import CasSimulator

URL = "http://sim/v1/tickets"
GOP = "http://sim/gop"


@pytest.fixture
def cas(sim_clock: SimClock) -> CasSimulator:
    return CasSimulator(sim_clock)


@pytest.fixture
def http(cas: CasSimulator) -> TestClient:
    return TestClient(cas.app, base_url="http://sim")


def _refused(ask: Callable[[], object]) -> str:
    with pytest.raises(ConnectorError) as caught:
        ask()
    return caught.value.code


def test_the_ticket_is_kept_while_it_is_used(http: TestClient) -> None:
    now = 0.0
    store = TicketStore(lambda: now)

    def ticket() -> str:
        return CasClient(URL, "demo", "demo", http, store).ticket()

    first = ticket()
    for minutes in (35, 70, 105):  # every use counts
        now = minutes * 60
        assert ticket() == first
    now = 120 * 60  # but not beyond two hours
    second = ticket()
    assert second != first
    now += 45 * 60  # not used for too long
    assert ticket() != second


def test_a_kept_ticket_does_not_help_a_wrong_password(http: TestClient) -> None:
    store = TicketStore()
    CasClient(URL, "demo", "demo", http, store).ticket()
    wrong = CasClient(URL, "demo", "wrong", http, store)
    assert _refused(wrong.ticket) == "connector_login"
    assert _refused(lambda: wrong.service_ticket(GOP)) == "connector_login"


def test_a_service_ticket_opens_one_request(cas: CasSimulator, http: TestClient) -> None:
    client = CasClient(URL, "demo", "demo", http)
    first, second = client.service_ticket(GOP), client.service_ticket(GOP)
    assert first != second
    assert cas.use(first, GOP)
    assert not cas.use(first, GOP)
    assert not cas.use(second, "http://sim/other")


def test_a_ticket_that_ended_early_is_replaced(
    cas: CasSimulator, http: TestClient, sim_clock: SimClock
) -> None:
    client = CasClient(URL, "demo", "demo", http)
    old = client.ticket()
    sim_clock.now += timedelta(hours=3)  # the store still believes in it
    assert cas.use(client.service_ticket(GOP), GOP)
    assert client.ticket() != old
    late = client.service_ticket(GOP)
    sim_clock.now += timedelta(minutes=2)
    assert not cas.use(late, GOP)


def test_forgetting_leaves_a_newer_ticket(http: TestClient) -> None:
    client = CasClient(URL, "demo", "demo", http)
    old, new = client.sign_in(), client.sign_in()
    client.forget(old)
    assert client.ticket() == new


@pytest.mark.parametrize(("status", "text"), [(200, "TGT-1"), (201, "<html>"), (404, "")])
def test_an_unexpected_answer_is_reported(status: int, text: str) -> None:
    transport = httpx2.MockTransport(lambda _: httpx2.Response(status, text=text))
    client = CasClient(URL, "u", "p", httpx2.Client(transport=transport))
    assert _refused(client.ticket) == "connector_answer"


def test_tickets_that_are_never_taken_end_the_attempt() -> None:
    def answer(request: httpx2.Request) -> httpx2.Response:
        signs_in = request.url.path.endswith("tickets")
        return httpx2.Response(201, text="TGT-1") if signs_in else httpx2.Response(404)

    client = CasClient(URL, "u", "p", httpx2.Client(transport=httpx2.MockTransport(answer)))
    assert _refused(lambda: client.service_ticket(GOP)) == "connector_login"


def test_no_ticket_and_no_password_in_the_log(caplog: pytest.LogCaptureFixture) -> None:
    def answer(request: httpx2.Request) -> httpx2.Response:
        signs_in = request.url.path.endswith("tickets")
        text = "TGT-hidden" if signs_in else "broken ST-hidden"
        return httpx2.Response(201 if signs_in else 200, text=text)

    caplog.set_level(logging.DEBUG)
    http = httpx2.Client(transport=httpx2.MockTransport(answer))
    client = CasClient(URL, "user", "secret-word", http)
    with pytest.raises(ConnectorError) as caught:
        client.service_ticket(GOP)
    for word in ("hidden", "secret-word"):
        assert word not in caplog.text + str(caught.value)


def test_jobs_share_one_sign_in(
    settings: Settings, sim_http: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    signed_in: list[str] = []
    real = CasClient.sign_in

    def count(client: CasClient) -> str:
        signed_in.append("x")
        return real(client)

    monkeypatch.setattr(CasClient, "sign_in", count)
    for _ in range(3):
        with service.market_data(settings) as source:
            source.system_marginal_prices(date(2026, 4, 9), date(2026, 4, 9))
    assert len(signed_in) == 1
