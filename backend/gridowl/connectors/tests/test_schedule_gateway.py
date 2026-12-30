# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Contract of `ScheduleGateway`, and what is special about TPYS."""

import xml.etree.ElementTree as ET
from collections.abc import Callable, Sequence
from datetime import date, timedelta
from decimal import Decimal
from typing import cast

import httpx2
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from gridowl.conftest import SimClock
from gridowl.connectors import tpys_xml
from gridowl.connectors.base import (
    AvailableHour,
    ConnectorError,
    Instruction,
    Participant,
    ParticipantRole,
    Regulation,
    ScheduleGateway,
    Shortfall,
    WriteMode,
)
from gridowl.connectors.cas import CasClient, TicketStore
from gridowl.connectors.tpys import TpysClient, rest_url
from gridowl.connectors.transparency import TransparencyClient
from gridowl.core.time import day_hours, day_start
from sim.tpys.app import TpysSimulator

URL = "http://sim/tpys/dgp"
TODAY = date(2026, 4, 10)
DAY = timedelta(days=1)
TOMORROW = TODAY + DAY
SENDER = Participant("DEMO-PARTY", ParticipantRole.GENERATOR)
HYDRO, SUPPLY = "DEMO-HYDRO-1", "DEMO-UNIT-1"


def _client(http: httpx2.Client, mode: WriteMode = WriteMode.APPROVE) -> TpysClient:
    return TpysClient(URL, "demo", "demo", http, mode, lambda _: None)


@pytest.fixture
def gateway(sim_http: TestClient, sim_clock: SimClock) -> ScheduleGateway:
    """While both windows are open."""
    cast(FastAPI, sim_http.app).state.tpys.capacity[2] = Decimal(300)
    sim_clock.now = day_start(TODAY) + timedelta(hours=14, minutes=30)
    return _client(sim_http)


@pytest.fixture
def simulator(sim_http: TestClient) -> TpysSimulator:
    return cast(FastAPI, sim_http.app).state.tpys


def _day(*megawatts: str) -> tuple[Decimal, ...]:
    """The last value for the rest of the day."""
    values = [Decimal(text) for text in megawatts]
    return (*values, *[values[-1]] * (24 - len(values)))


def _available(megawatts: int, reason: Shortfall | None = None) -> list[AvailableHour]:
    lacking = {reason: Decimal(300 - megawatts)} if reason else {}
    return [AvailableHour(Decimal(megawatts), lacking)] * 24


def _fails(ask: Callable[[], object]) -> tuple[str, str]:
    with pytest.raises(ConnectorError) as caught:
        ask()
    return caught.value.code, str(caught.value)


def test_what_is_sent_is_what_is_stored(gateway: ScheduleGateway) -> None:
    assert gateway.schedules(TOMORROW) == {}
    plans = {HYDRO: _day("10", "250.5", "20", "0"), SUPPLY: _day("-4.2", "-3.9")}
    gateway.send_schedules(TOMORROW, SENDER, plans)
    assert gateway.schedules(TOMORROW) == plans
    gateway.send_schedules(TOMORROW, SENDER, {HYDRO: _day("7")})  # the other unit stays
    assert gateway.schedules(TOMORROW) == plans | {HYDRO: _day("7")}
    assert gateway.schedules(TOMORROW + DAY) == {}


def test_availability_limits_the_schedule(gateway: ScheduleGateway) -> None:
    code, said = _fails(lambda: gateway.send_availability(TOMORROW, 2, _available(200)))
    assert (code, said) == ("connector_refused", "Eksik gücün nedeni belirtilmelidir (SIM-6)")
    gateway.send_availability(TOMORROW, 2, _available(200, Shortfall.SOURCE))
    assert gateway.availabilities(TOMORROW) == {HYDRO: _day("200")}
    code, said = _fails(lambda: gateway.send_schedules(TOMORROW, SENDER, {HYDRO: _day("201")}))
    assert (code, said) == ("connector_refused", "KGÜP, EAK değerini aşamaz (SIM-4)")
    assert gateway.schedules(TOMORROW) == {}
    gateway.send_schedules(TOMORROW, SENDER, {HYDRO: _day("200")})


@pytest.mark.parametrize(
    ("hours", "availability", "schedule"),
    [(8.9, False, False), (9, True, False), (13.9, True, False), (14, True, True), (15.5, 0, 0)],
)
def test_the_windows_of_the_day(
    gateway: ScheduleGateway,
    sim_clock: SimClock,
    hours: float,
    availability: bool,
    schedule: bool,
) -> None:
    sim_clock.now = day_start(TODAY) + timedelta(hours=hours)

    def taken(ask: Callable[[], object]) -> bool:
        try:
            ask()
        except ConnectorError as error:
            if error.code != "connector_refused":
                raise
            return False
        return True

    assert taken(lambda: gateway.send_availability(TOMORROW, 2, _available(300))) == availability
    plan = {HYDRO: _day("7")}
    assert taken(lambda: gateway.send_schedules(TOMORROW, SENDER, plan)) == schedule
    assert not taken(lambda: gateway.send_schedules(TODAY, SENDER, plan))


def test_an_update_during_the_day(gateway: ScheduleGateway, sim_clock: SimClock) -> None:
    def refused(hours: list[AvailableHour], why: str | None = "Test") -> str:
        code, said = _fails(lambda: gateway.send_availability(TOMORROW, 2, hours, why))
        assert code == "connector_refused"
        return said.partition("(")[2].rstrip(")")

    full, less = _available(300), _available(200, Shortfall.EXTERNAL)
    assert refused(less) == "SIM-1"  # the ordinary window is still open
    sim_clock.now = day_start(TODAY) + timedelta(hours=16)
    assert refused(less) == "SIM-9"
    sim_clock.now -= timedelta(hours=2)
    gateway.send_availability(TOMORROW, 2, full)
    sim_clock.now = day_start(TOMORROW) + timedelta(hours=9, minutes=30)
    assert refused(full[:10] + less[10:], " ") == "SIM-8"
    assert refused(full[:9] + less[9:]) == "SIM-10"  # the hour from nine has begun
    gateway.send_availability(TOMORROW, 2, full[:10] + less[10:], "Test")
    assert gateway.availabilities(TOMORROW) == {HYDRO: _day(*["300"] * 10, "200")}
    sim_clock.now = day_start(TOMORROW + DAY)
    assert refused(full) == "SIM-1"


def test_instructions(
    gateway: ScheduleGateway, simulator: TpysSimulator, sim_clock: SimClock
) -> None:
    at = day_start(TODAY) + timedelta(hours=15, minutes=10)
    rows = [
        Instruction("1", HYDRO, Regulation.UP, at, at + timedelta(minutes=80), Decimal("12.5")),
        Instruction("2", SUPPLY, Regulation.DOWN, at + DAY, at + DAY * 2, Decimal(3)),
    ]
    simulator.instructions[TODAY] = rows
    assert gateway.instructions(TODAY) == []  # not given yet
    sim_clock.now = at
    assert gateway.instructions(TODAY) == rows[:1]
    sim_clock.now = at + DAY
    assert gateway.instructions(TODAY) == rows


def test_the_state_of_the_system(gateway: ScheduleGateway, sim_http: TestClient) -> None:
    hours = gateway.system_hours(TODAY)
    assert [hour.start for hour in hours] == day_hours(TODAY)[:10]  # it is half past two
    cas = CasClient("http://sim/cas/v1/tickets", "demo", "demo", sim_http, TicketStore())
    published = TransparencyClient("http://sim/transparency/electricity-service", cas, sim_http)
    prices = published.system_marginal_prices(TODAY, TODAY)
    assert [hour.price for hour in hours] == [price.value for price in prices]
    ways = published.system_directions(TODAY, TODAY)
    assert [hour.direction for hour in hours] == [way.direction for way in ways]


def test_unknown_units_are_refused(gateway: ScheduleGateway) -> None:
    plan = {"NOBODY": _day("7")}
    assert _fails(lambda: gateway.send_schedules(TOMORROW, SENDER, plan))[0] == "connector_refused"
    nobody = lambda: gateway.send_availability(TOMORROW, 99, _available(300))  # noqa: E731
    assert _fails(nobody)[0] == "connector_refused"


def test_only_a_mode_that_sends_sends(gateway: ScheduleGateway, sim_http: TestClient) -> None:
    reader = TpysClient(URL, "demo", "demo", sim_http)
    for ask in (
        lambda: reader.send_schedules(TOMORROW, SENDER, {HYDRO: _day("7")}),
        lambda: reader.send_availability(TOMORROW, 2, _available(300)),
    ):
        assert _fails(ask)[0] == "connector_prepare_only"
    assert (reader.schedules(TOMORROW), reader.availabilities(TOMORROW)) == ({}, {})


def test_a_wrong_password(sim_http: TestClient) -> None:
    client = TpysClient(URL, "demo", "wrong", sim_http, WriteMode.APPROVE)
    assert _fails(lambda: client.schedules(TODAY))[0] == "connector_login"
    ask = lambda: client.send_schedules(TOMORROW, SENDER, {HYDRO: _day("7")})  # noqa: E731
    assert _fails(ask)[0] == "connector_login"


def test_a_lost_answer_is_not_sent_again(
    gateway: ScheduleGateway, simulator: TpysSimulator
) -> None:
    simulator.lose_next_answer = True
    ask = lambda: gateway.send_schedules(TOMORROW, SENDER, {HYDRO: _day("7")})  # noqa: E731
    assert _fails(ask)[0] == "connector_unknown"
    assert gateway.schedules(TOMORROW) == {HYDRO: _day("7")}  # it did arrive
    simulator.drop_next_message = True
    lost = lambda: gateway.send_availability(TOMORROW, 2, _available(300))  # noqa: E731
    assert _fails(lost)[0] == "connector_unknown"
    assert gateway.availabilities(TOMORROW) == {}


def test_the_document_follows_the_guide() -> None:
    created = day_start(TODAY)
    plans = {HYDRO: _day("10", "250", "20"), SUPPLY: _day("-4.2")}
    document = tpys_xml.schedule_document(TOMORROW, SENDER, plans, created)
    fields = {field.tag: field.get("v") for field in document if len(field) == 0}
    assert fields["DocumentIdentification"] == "DEMO-PARTY0000000000000001001"
    assert fields["ResourceScheduleTimeInterval"] == "2026-04-11T00:00Z/2026-04-11T23:59Z"
    assert (fields["DocumentType"], fields["SenderRole"]) == ("A14", "A06")
    hydro, supply = document.findall("PlannedResourceTimeSeries")

    def values(series: ET.Element, path: str) -> list[str | None]:
        return [found.get("v") for found in series.findall(path)]

    # the rise of 240 MW in the second hour is told in quarters, the fall after it is not
    assert values(hydro, "Period/Resolution")[:4] == ["PT1H", "PT15M", "PT1H", "PT1H"]
    assert len(values(hydro, "Period")) == 24
    assert values(hydro, "Period/Interval/Qty")[:6] == ["10", "250", "250", "250", "250", "20"]
    assert values(supply, "BusinessType") == ["A04"]
    assert values(supply, "Period/Interval/Qty")[0] == "4.2"


def test_a_schedule_that_cannot_be_written() -> None:
    for wrong in (_day("7")[:23], _day("7", "-7")):
        with pytest.raises(ValueError, match=r"24 hours|either"):
            tpys_xml.schedule_document(TOMORROW, SENDER, {HYDRO: wrong}, day_start(TODAY))


@pytest.mark.parametrize(
    ("soap", "rest"),
    [
        ("https://ws/apigateway/prod/dgp", "https://ws/apigateway/prod/dgprest/DgpServiceRest"),
        ("https://ws/apigateway/dgptest", "https://ws/apigateway/test/dgprest/DgpServiceRest"),
    ],
)
def test_the_rest_address(soap: str, rest: str) -> None:
    assert rest_url(soap) == rest


def _always(body: bytes, status: int = 200) -> TpysClient:
    def answer(_: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(status, content=body)

    return _client(httpx2.Client(transport=httpx2.MockTransport(answer)))


def _stored(document: ET.Element) -> bytes:
    return tpys_xml.request("getKgupOrgResponse", document)


def _broken(change: Callable[[ET.Element], object]) -> bytes:
    document = tpys_xml.schedule_document(TOMORROW, SENDER, {HYDRO: _day("7")}, day_start(TODAY))
    [series] = document.findall("PlannedResourceTimeSeries")
    change(series)
    return _stored(document)


def _set(series: ET.Element, path: str, value: str) -> None:
    found = series.find(path)
    assert found is not None
    found.set("v", value)


BOMB = b"""<?xml version="1.0"?><!DOCTYPE a [<!ENTITY b "cccc">]>
<Envelope xmlns="http://schemas.xmlsoap.org/soap/envelope/"><Body><a>&b;</a></Body></Envelope>"""


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"<html/>",
        BOMB,
        BOMB.decode().encode("utf-16"),
        b" " * (tpys_xml.MAX_BYTES + 1),
        tpys_xml.request("another"),
        _broken(lambda series: series.remove(series.findall("Period")[3])),
        _broken(lambda series: series.append(series.findall("Period")[3])),
        _broken(lambda series: _set(series, "Period/Interval/Qty", "NaN")),
        _broken(lambda series: _set(series, "Period/Interval/Qty", "x")),
        _broken(lambda series: _set(series, "Period/Resolution", "PT30M")),
        _broken(lambda series: _set(series, "Period/TimeInterval", "2026-04-12T00:00Z/x")),
        _broken(lambda series: _set(series, "BusinessType", "A99")),
    ],
)
def test_an_answer_that_cannot_be_read(raw: bytes) -> None:
    client = _always(raw)
    assert _fails(lambda: client.schedules(TOMORROW))[0] == "connector_answer"
    ask = lambda: client.send_schedules(TOMORROW, SENDER, {HYDRO: _day("7")})  # noqa: E731
    assert _fails(ask)[0] == "connector_unknown"
    ask = lambda: client.send_availability(TOMORROW, 2, _available(300))  # noqa: E731
    assert _fails(ask)[0] == "connector_unknown"


INSTRUCTION = {
    "talimatNo": "7",
    "uevcb": HYDRO,
    "tip": "YAL",
    "baslangic": "2026-04-10T10:00",
    "bitis": "2026-04-10T11:00",
    "miktar": "5",
}
STATE = {"saat": "0", "fiyat": "1500", "durum": "1"}


@pytest.mark.parametrize(
    "change",
    [
        {"tip": "?"},
        {"miktar": "0"},
        {"miktar": "NaN"},
        {"talimatNo": ""},
        {"bitis": "2026-04-10T10:00"},
        {"bitis": "10.04.2026"},
        {"saat": "24"},
        {"saat": "x"},
        {"fiyat": "Infinity"},
        {"durum": "4"},
    ],
)
def test_rows_that_cannot_be_read(change: dict[str, str]) -> None:
    def rows(name: str, *many: dict[str, str]) -> list[ET.Element]:
        made: list[ET.Element] = []
        for fields in many:
            made.append(ET.Element(name))
            for field, text in fields.items():
                ET.SubElement(made[-1], field).text = text
        return made

    good = INSTRUCTION if change.keys() <= INSTRUCTION.keys() else STATE
    method, name = ("getTalimat", "talimat") if good is INSTRUCTION else ("getSmf", "smf")

    def ask(*many: dict[str, str]) -> Sequence[object]:
        client = _always(tpys_xml.request(f"{method}Response", *rows(name, *many)))
        read = client.instructions if good is INSTRUCTION else client.system_hours
        return read(TODAY)

    assert len(ask(good)) == 1
    assert _fails(lambda: ask(good | change))[0] == "connector_answer"
    assert _fails(lambda: ask(good, good))[0] == "connector_answer"
