# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The monthly report, with prices worked out by hand and against the simulated settlement."""

import io
from datetime import date, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy.orm import Session

from gridowl.connectors.base import SystemDirection
from gridowl.core.time import day_start, utc_now
from gridowl.metering.models import Direction
from gridowl.settlement import report
from gridowl.settlement.models import SettledImbalance, Settlement
from gridowl.settlement.tests.conftest import DAY, HOURS, Desk

DEFICIT, SURPLUS = SystemDirection.DEFICIT, SystemDirection.SURPLUS
MARCH = date(2026, 3, 1)
NOW = day_start(date(2026, 4, 20))


def _settle(desk: Desk, *rows: tuple[datetime, float, float, float, float, float]) -> None:
    now = utc_now()
    settlement = Settlement(
        organization_id=desk.user.organization_id,
        party_id=desk.party.id,
        period=MARCH,
        version=MARCH,
        published_at=now,
        received_at=now,
    )
    desk.session.add(settlement)
    desk.session.flush()
    for hour, matched, matched_amount, metered, imbalance, amount in rows:
        desk.session.add(
            SettledImbalance(
                settlement_id=settlement.id,
                hour=hour,
                matched_mwh=matched,
                matched_amount=matched_amount,
                metered_mwh=metered,
                imbalance_mwh=imbalance,
                imbalance_amount=amount,
            )
        )
    desk.session.commit()


@pytest.fixture
def month(desk: Desk) -> Desk:
    desk.unit("S", Direction.CONSUMPTION, [12.0, 9.5, 10.0, 10.0])
    desk.result(100, 100, 100, 100, 100)
    desk.prices((2000, 2500, DEFICIT), (2000, 1500, SURPLUS), (2000, 2500, DEFICIT))
    return desk


def test_a_month(month: Desk, session: Session) -> None:
    found = report.of_month(session, month.party, MARCH, NOW)
    totals = found.totals
    # the fourth hour has no price; without imbalance it still counts
    assert (totals.hours, found.hours_expected) == (4, 31 * 24)
    assert (totals.bought_mwh, totals.sold_mwh) == (40, 0)
    assert totals.metered_mwh == pytest.approx(-41.5)
    assert (totals.shortage_mwh, totals.surplus_mwh) == pytest.approx((2, 0.5))
    assert totals.imbalance_amount == pytest.approx(-5300 + 705)
    assert totals.trade_amount == pytest.approx(-60000)
    assert totals.result == pytest.approx(-64595)
    assert found.cost == pytest.approx(1300 + 295)
    assert found.settled is None
    assert found.reasons == {
        report.Reason.NO_POSITION: 31 * 24 - 5,
        report.Reason.NO_READING: 31 * 24 - 4,
        report.Reason.NO_PRICE: 31 * 24 - 3,
        report.Reason.NOT_APPROVED: 4,
    }
    [unit] = found.units
    assert (unit.name, unit.hours, unit.hours_expected) == ("S", 4, 31 * 24)
    assert unit.metered_mwh == pytest.approx(41.5)
    assert (unit.offered_mwh, unit.offered_days, unit.forecast_mape) == (None, 0, None)

    # the sums are those of the hours
    hours = [hour for hour in found.hours if hour.amount is not None]
    assert totals.imbalance_amount == pytest.approx(sum(hour.amount or 0 for hour in hours))
    assert totals.surplus_mwh - totals.shortage_mwh == pytest.approx(
        sum(hour.imbalance_mwh or 0 for hour in hours)
    )
    assert totals.bought_mwh + totals.metered_mwh == pytest.approx(
        totals.surplus_mwh - totals.shortage_mwh
    )


def test_a_running_month(month: Desk, session: Session) -> None:
    now = day_start(DAY) + timedelta(days=1, hours=9)
    found = report.of_month(session, month.party, MARCH, now)
    assert found.hours_expected == 10 * 24
    assert found.reasons[report.Reason.RUNNING] == 21
    first = report.of_month(session, month.party, MARCH, day_start(MARCH))
    assert (first.hours_expected, first.reasons) == (0, {report.Reason.RUNNING: 31})
    assert first.units == []


def test_a_difference_is_told_by_its_part(month: Desk, session: Session) -> None:
    _settle(
        month,
        # half a MWh more was measured: 0.5 x 2650
        (HOURS[0], 10, -20000, -12.5, -2.5, -6625),
        # 0.1 MWh less was matched, and the price is 10 higher
        (HOURS[1], 9.9, -19800, -9.5, 0.4, 0.4 * 1420),
        # 1 MWh came in intraday; the own calculation had no imbalance
        (HOURS[2], 10, -20000, -10, 1, 1940),
        # not computed here
        (HOURS[4], 10, -20000, -11, -1, -2650),
    )
    found = report.of_month(session, month.party, MARCH, NOW)
    settled = found.settled
    assert settled
    parts = settled.parts
    assert parts.metered == pytest.approx(-1325)
    assert parts.trade == pytest.approx(-142)
    assert parts.price == pytest.approx(0.5 * 10)
    assert parts.other == pytest.approx(1940)
    assert parts.hours == pytest.approx(-2650)
    gap = settled.totals.imbalance_amount - found.totals.imbalance_amount
    whole = parts.trade + parts.metered + parts.other + parts.price + parts.hours
    assert whole == pytest.approx(gap)


def test_a_settled_hour_without_imbalance(month: Desk, session: Session) -> None:
    _settle(month, (HOURS[0], 10, -20000, -10, 0, 0))
    settled = report.of_month(session, month.party, MARCH, NOW).settled
    assert settled
    assert settled.parts.metered == pytest.approx(5300)
    assert settled.parts.price == pytest.approx(0)
    assert settled.parts.hours == pytest.approx(-705)  # the second hour is only here


def _cells(content: bytes) -> dict[str, list[list[Any]]]:
    book = load_workbook(io.BytesIO(content))
    return {sheet.title: [list(row) for row in sheet.iter_rows(values_only=True)] for sheet in book}


def test_page_and_file_say_the_same(month: Desk, client: TestClient) -> None:
    _settle(month, (HOURS[0], 10, -20000, -12.5, -2.5, -6625))
    at = {"party_id": month.party.id, "period": "2026-03-01"}
    said = client.get("/api/settlement/report", params=at).json()
    assert said["totals"]["result"] == pytest.approx(-64595)
    answer = client.get("/api/settlement/report/file", params=at)
    assert 'filename="rapor_2026-03_P.xlsx"' in answer.headers["content-disposition"]
    found = _cells(answer.content)
    assert list(found) == ["Özet", "Birimler", "Saatler"]
    summary = {row[0]: row[2:] for row in found["Özet"][1:]}
    assert summary["Toplam (alınacak +, ödenecek −)"][:2] == pytest.approx([-64595, -26625])
    assert summary["Fark: sayaç verisi"][2] == pytest.approx(-1325)
    assert summary["Okuması eksik"][0] == said["reasons"]["no_reading"]
    assert len(found["Saatler"]) == 1 + said["hours_expected"]
    amounts = [row[9] for row in found["Saatler"][1:] if row[9] is not None]
    assert sum(amounts) == pytest.approx(said["totals"]["imbalance_amount"])
    assert client.get("/api/settlement/report", params=at | {"party_id": 0}).status_code == 404
