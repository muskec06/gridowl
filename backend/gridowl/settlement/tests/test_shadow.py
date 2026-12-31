# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Two offers against the same metering and prices, worked out by hand."""

import io
from datetime import datetime, time, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.connectors.base import SystemDirection
from gridowl.connectors.tests.test_meter_layout import workbook
from gridowl.core.models import AuditLog
from gridowl.core.time import MARKET_TZ
from gridowl.forecast.models import ForecastRun, ForecastValue, Method
from gridowl.metering.models import Direction, SettlementUnit
from gridowl.offers.models import Offer, OfferHour, OfferSource, OfferState
from gridowl.settlement.tests.conftest import DAY, HOURS, Desk

DEFICIT = SystemDirection.DEFICIT
PRICES = [(2000.0, 2500.0, DEFICIT)] * 24


def _forecast(desk: Desk, unit: SettlementUnit, mwh: float, at: time) -> None:
    issued = datetime.combine(DAY - timedelta(days=1), at, tzinfo=MARKET_TZ)
    desk.session.add(
        ForecastRun(
            organization_id=unit.organization_id,
            settlement_unit_id=unit.id,
            day=DAY,
            issued_at=issued,
            method=Method.MODEL,
            input_hash="0" * 64,
            known_until=issued,
            filled_share=0,
            correction=1,
            values=[ForecastValue(hour=h, mwh=mwh, uncorrected_mwh=mwh) for h in HOURS],
        )
    )
    desk.session.commit()


def _approve(desk: Desk, unit: SettlementUnit, lots: int) -> None:
    desk.session.add(
        Offer(
            organization_id=unit.organization_id,
            settlement_unit_id=unit.id,
            day=DAY,
            version=1,
            state=OfferState.APPROVED,
            source=OfferSource.MANUAL,
            hours=[OfferHour(hour=hour, lots=lots) for hour in HOURS],
        )
    )
    desk.session.commit()


def _give(desk: Desk, unit: SettlementUnit, lots: list[int] | None) -> int:
    body = {"settlement_unit_id": unit.id, "day": str(DAY), "lots": lots}
    return desk.client.put("/api/given-offers", json=body).status_code


def _day(desk: Desk, unit: SettlementUnit) -> dict[str, Any]:
    at = {"settlement_unit_id": unit.id, "period": str(DAY)}
    answer = desk.client.get("/api/settlement/shadow", params=at)
    assert answer.status_code == 200, answer.text
    [day] = [row for row in answer.json() if row["day"] == str(DAY)]
    return day


def test_the_forecast_from_before_the_gate_stands_in(desk: Desk) -> None:
    unit = desk.unit("S", Direction.CONSUMPTION, [10.0, 10.0])
    desk.prices(*PRICES)
    assert _day(desk, unit)["source"] is None
    _forecast(desk, unit, 9.96, time(12, 30))
    _forecast(desk, unit, 12, time(12, 31))  # too late to be offered
    day = _day(desk, unit)
    assert (day["source"], day["given"], day["compared"], day["saved"]) == (
        "forecast",
        False,
        0,
        None,
    )
    assert _give(desk, unit, [90] + [110] * 23) == 204
    day = _day(desk, unit)
    assert (day["compared"], day["metered_mwh"], day["given"]) == (2, 20, True)
    assert day["given_side"]["error_mwh"] == pytest.approx(2)
    assert day["given_side"]["offered_mwh"] == pytest.approx(20)
    assert day["ours_side"] == {"offered_mwh": 20, "error_mwh": 0, "cost": 0}
    # the page of the imbalance says the same of an offer that was really matched
    desk.result(90, 110)
    assert day["given_side"]["cost"] == pytest.approx(desk.day()["cost"])
    assert day["saved"] == pytest.approx(day["given_side"]["cost"])
    assert day["saved"] > 0


def test_an_approved_offer_counts_before_the_forecast(desk: Desk) -> None:
    unit = desk.unit("S", Direction.CONSUMPTION, [10.0])
    _forecast(desk, unit, 10, time(9))
    _approve(desk, unit, 80)
    _give(desk, unit, [100] * 24)
    day = _day(desk, unit)
    assert day["source"] == "approved"
    assert day["ours_side"]["error_mwh"] == pytest.approx(2)
    assert (day["ours_side"]["cost"], day["saved"]) == (None, None)  # no prices yet
    desk.prices(*PRICES)
    assert _day(desk, unit)["saved"] < 0


def test_a_plant_sells(desk: Desk) -> None:
    unit = desk.unit("G", Direction.GENERATION, [5.0])
    desk.prices(*PRICES)
    _approve(desk, unit, 50)
    _give(desk, unit, [70] * 24)
    day = _day(desk, unit)
    assert (day["metered_mwh"], day["given_side"]["error_mwh"]) == (5, pytest.approx(2))
    # 2 MWh short: 2500 x (1 + share) paid instead of the 2000 it was sold for
    assert day["given_side"]["cost"] > 2 * 500
    assert day["ours_side"]["cost"] == 0


def test_enter_change_and_take_back(desk: Desk, session: Session) -> None:
    unit = desk.unit("S", Direction.CONSUMPTION, [10.0])
    assert _give(desk, unit, [1] * 23) == 409
    assert _give(desk, unit, [-1] * 24) == 422
    assert _give(desk, unit, [100] * 24) == 204
    assert _give(desk, unit, [100] * 24) == 204  # nothing changes, nothing is written
    at: dict[str, Any] = {"settlement_unit_id": unit.id, "day": str(DAY)}
    assert desk.client.get("/api/given-offers", params=at).json() == {"lots": [100] * 24}
    assert _give(desk, unit, None) == 204
    assert _day(desk, unit)["given"] is False
    log = select(AuditLog.action).where(AuditLog.object_type == "given_offer")
    assert list(session.scalars(log.order_by(AuditLog.id))) == ["update", "delete"]


def _upload(client: TestClient, unit: SettlementUnit, content: bytes) -> Any:
    return client.post(
        f"/api/given-offers/file?settlement_unit_id={unit.id}",
        files={"file": ("a.xlsx", content)},
    ).json()


def test_a_month_by_workbook(desk: Desk) -> None:
    unit = desk.unit("S", Direction.CONSUMPTION, [10.0])
    _give(desk, unit, [100] * 24)
    at = {"settlement_unit_id": unit.id, "period": str(DAY)}
    template = desk.client.get("/api/given-offers/file", params=at).content
    assert _upload(desk.client, unit, template) == {"days": 1, "changed": 0}
    book: Workbook = load_workbook(io.BytesIO(template))
    page = book.worksheets[0]
    assert page.max_row == 31 * 24 + 1
    for row in range(2, 26):
        page.cell(row, 3, 12.3)
    out = io.BytesIO()
    book.save(out)
    assert _upload(desk.client, unit, out.getvalue()) == {"days": 2, "changed": 1}
    page.cell(2, 3).value = None
    out = io.BytesIO()
    book.save(out)
    assert _upload(desk.client, unit, out.getvalue())["code"] == "hours_incomplete"


@pytest.mark.parametrize(
    ("rows", "code"),
    [
        ([["a"]], "missing_columns"),
        ([["Gün", "Saat", "MWh"]], "no_rows"),
        ([["Gün", "Saat", "MWh"], ["10.03.2026", "00:00", 1.23]], "not_a_lot"),
        ([["Gün", "Saat", "MWh"], ["10.03.2026", "00:00", 99999]], "bad_value"),
        ([["Gün", "Saat", "MWh"], ["10.03.2026", "00:00", 1]], "hours_incomplete"),
    ],
)
def test_a_workbook_that_cannot_be_used(desk: Desk, rows: list[list[Any]], code: str) -> None:
    unit = desk.unit("S", Direction.CONSUMPTION, [10.0])
    assert _upload(desk.client, unit, workbook(*rows))["code"] == code
    assert _upload(desk.client, unit, b"x")["code"] == "not_a_workbook"


def test_the_comparison_as_a_workbook(desk: Desk) -> None:
    unit = desk.unit("S", Direction.CONSUMPTION, [10.0])
    _forecast(desk, unit, 10, time(9))
    _give(desk, unit, [90] * 24)
    desk.prices(*PRICES)
    at = {"settlement_unit_id": unit.id, "period": str(DAY)}
    answer = desk.client.get("/api/settlement/shadow/file", params=at)
    book = load_workbook(io.BytesIO(answer.content))
    days, hours = book.worksheets
    assert (days.max_row, hours.max_row) == (2, 2)  # one day with one hour that has all three
    assert days.cell(2, 11).value == pytest.approx(_day(desk, unit)["saved"])
