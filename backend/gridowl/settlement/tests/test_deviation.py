# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The charge for leaving the schedule, worked out by hand from decision 14907."""

from collections.abc import Sequence
from datetime import date, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy.orm import Session

from gridowl.connectors.base import MarketPrice, Regulation
from gridowl.connectors.models import ConnectorAccount, ConnectorKind
from gridowl.connectors.outbox import SendState
from gridowl.core.time import day_hours, day_start, utc_now
from gridowl.market import service as market
from gridowl.market.models import Series
from gridowl.metering import readings
from gridowl.metering.models import (
    Direction,
    LicenseType,
    Meter,
    Plant,
    Quality,
    SettlementUnit,
    Technology,
)
from gridowl.metering.readings import HourValue
from gridowl.notify import events
from gridowl.offers.models import Offer, OfferHour, OfferSource, OfferState
from gridowl.schedules.models import NoticeKind, ScheduleSending, UnitInstruction
from gridowl.settlement import deviation, report
from gridowl.settlement.models import SettlementInvoice
from gridowl.settlement.tests.conftest import Desk

DAY = date(2027, 3, 10)


def _measure(desk: Desk, unit: SettlementUnit, day: date, mwh: Sequence[float]) -> None:
    meter = desk.session.query(Meter).filter_by(settlement_unit_id=unit.id).one()
    consumes = unit.direction is Direction.CONSUMPTION
    rows = [
        HourValue(hour, v if consumes else None, None if consumes else v, Quality.MEASURED)
        for hour, v in zip(day_hours(day), mwh, strict=False)
    ]
    readings.store(desk.session, meter, rows, "excel")
    desk.session.commit()


def _prices(desk: Desk, day: date, *rows: tuple[float, float]) -> None:
    for i, series in enumerate((Series.PTF, Series.SMF)):
        found = [MarketPrice(h, row[i], True) for h, row in zip(day_hours(day), rows, strict=False)]
        market.store(desk.session, series, found, utc_now())
    desk.session.commit()


def _offer(desk: Desk, unit: SettlementUnit, day: date, lots: int) -> None:
    desk.session.add(
        Offer(
            organization_id=unit.organization_id,
            settlement_unit_id=unit.id,
            day=day,
            version=1,
            state=OfferState.APPROVED,
            source=OfferSource.MANUAL,
            hours=[OfferHour(hour=hour, lots=lots) for hour in day_hours(day)],
        )
    )
    desk.session.commit()


def _at_tpys(desk: Desk, unit: SettlementUnit, day: date, megawatts: float) -> None:
    account = ConnectorAccount(
        organization_id=unit.organization_id,
        name=f"TPYS {unit.id}",
        kind=ConnectorKind.TPYS,
        base_url="http://127.0.0.1",
        user_name="u",
        secret="unused",
        enabled=True,
        party_id=unit.party_id,
    )
    desk.session.add(account)
    desk.session.flush()
    desk.session.add(
        ScheduleSending(
            organization_id=unit.organization_id,
            connector_account_id=account.id,
            settlement_unit_id=unit.id,
            party_id=unit.party_id,
            state=SendState.CONFIRMED,
            started_at=utc_now(),
            day=day,
            kind=NoticeKind.SCHEDULE,
            found=False,
            megawatts=[megawatts] * 24,
            sources=[],
        )
    )
    desk.session.commit()


def _plant(desk: Desk, technology: Technology, license_type: LicenseType) -> SettlementUnit:
    unit = desk.unit("G", Direction.GENERATION, [])
    desk.session.add(
        Plant(
            organization_id=unit.organization_id,
            name="G",
            technology=technology,
            license_type=license_type,
            installed_mw=20.0,
            schedule_notification=True,
            settlement_unit_id=unit.id,
        )
    )
    desk.session.commit()
    return unit


def _ask(desk: Desk, day: date) -> list[dict[str, Any]]:
    at = {"party_id": desk.party.id, "day": str(day)}
    answer = desk.client.get("/api/settlement/deviation/month", params=at)
    assert answer.status_code == 200, answer.text
    return [row for row in answer.json() if row["day"] == str(day)]


def test_consumption(desk: Desk) -> None:
    unit = desk.unit("S", Direction.CONSUMPTION, [])
    _offer(desk, unit, DAY, 100)  # 10 MWh an hour, 3 MWh free
    _measure(desk, unit, DAY, [12, 14, 6, 13])
    _prices(desk, DAY, (2000, 2500), (2000, 2500), (100, 200), (2000, 2500))
    [row] = _ask(desk, DAY)
    assert (row["planned"], row["at_tpys"], row["hours"], row["outside_hours"]) == (
        True,
        False,
        4,
        2,
    )
    more, less = row["outside"]
    assert (more["planned_mwh"], more["metered_mwh"]) == (-10, -14)
    assert more["tolerated_mwh"] == pytest.approx(3)
    assert more["outside_mwh"] == pytest.approx(1)
    assert more["amount"] == pytest.approx(-25)  # 1 x 2500 x 0.01
    assert less["amount"] == pytest.approx(-7.5)  # 1 x 750 x 0.01, the price is lower
    assert row["amount"] == pytest.approx(-32.5)


@pytest.mark.parametrize(
    ("technology", "license_type", "free", "share"),
    [
        (Technology.SOLAR, LicenseType.LICENSED, 0.8, 0.05),
        (Technology.HYDRO, LicenseType.LICENSED, 0.5, 0.05),
        (Technology.SOLAR, LicenseType.UNLICENSED, 2.5, 0.01),
    ],
)
def test_plants(
    desk: Desk, technology: Technology, license_type: LicenseType, free: float, share: float
) -> None:
    unit = _plant(desk, technology, license_type)
    _at_tpys(desk, unit, DAY, 10)
    _measure(desk, unit, DAY, [6])
    _prices(desk, DAY, (2000, 1500))
    [row] = _ask(desk, DAY)
    assert row["at_tpys"] is True
    [hour] = row["outside"]
    assert hour["tolerated_mwh"] == pytest.approx(free)
    assert hour["amount"] == pytest.approx(-(4 - free) * 2000 * share)


def test_an_instruction_moves_what_is_expected(desk: Desk, session: Session) -> None:
    unit = _plant(desk, Technology.HYDRO, LicenseType.LICENSED)
    _at_tpys(desk, unit, DAY, 10)
    _measure(desk, unit, DAY, [6, 6])
    hour = day_start(DAY)
    session.add(
        UnitInstruction(
            organization_id=unit.organization_id,
            settlement_unit_id=unit.id,
            number="1",
            version=1,
            current=True,
            regulation=Regulation.DOWN,
            start_at=hour,
            end_at=hour + timedelta(hours=1),
            megawatts=4,
            received_at=utc_now(),
        )
    )
    session.commit()
    [row] = _ask(desk, DAY)
    assert (row["hours"], row["outside_hours"], row["amount"]) == (2, 1, None)  # no price yet
    assert row["outside"][0]["hour"] == (hour + timedelta(hours=1)).isoformat().replace(
        "+00:00", "Z"
    )


@pytest.mark.parametrize(
    ("day", "applies"),
    [
        (date(2026, 10, 31), (False, False)),
        (date(2026, 11, 1), (False, True)),
        (date(2026, 12, 31), (False, True)),
        (date(2027, 1, 1), (True, True)),
    ],
)
def test_from_which_day(desk: Desk, day: date, applies: tuple[bool, bool]) -> None:
    desk.unit("S", Direction.CONSUMPTION, [])
    _plant(desk, Technology.HYDRO, LicenseType.LICENSED)
    names = [row["unit"] for row in _ask(desk, day)]
    assert ("S" in names, "G" in names) == applies


def test_without_a_schedule_nothing_is_said(desk: Desk) -> None:
    unit = desk.unit("S", Direction.CONSUMPTION, [])
    _measure(desk, unit, DAY, [12])
    [row] = _ask(desk, DAY)
    assert (row["planned"], row["hours"], row["outside"]) == (False, 0, [])


def test_nothing_planned_tolerates_nothing() -> None:
    assert deviation.outside(0, -2, 0.3) == 2
    assert deviation.outside(-10, -13, 0.3) == 0


def test_yesterday_is_told_once_it_is_whole(desk: Desk, session: Session) -> None:
    unit = desk.unit("S", Direction.CONSUMPTION, [])
    _offer(desk, unit, DAY, 100)

    def told(now: datetime) -> list[dict[str, Any]]:
        found = events.current(session, unit.organization_id, now)
        return [event.data for event in found if event.kind == "left_schedule"]

    morning = day_start(DAY) + timedelta(days=1, hours=9)
    _measure(desk, unit, DAY, [10] * 22 + [20])
    assert told(morning) == []
    _measure(desk, unit, DAY, [10] * 22 + [20, 10])
    assert told(morning) == [{"unit": "S", "unit_id": unit.id, "day": str(DAY)}]
    assert told(morning + timedelta(days=1)) == []


def test_month_and_invoice(desk: Desk, session: Session) -> None:
    unit = desk.unit("S", Direction.CONSUMPTION, [])
    _offer(desk, unit, DAY, 100)
    _measure(desk, unit, DAY, [14])
    _prices(desk, DAY, (2000, 2500))
    now = day_start(date(2027, 4, 20))
    period = DAY.replace(day=1)
    found = report.of_month(session, desk.party, period, now).deviation
    assert found
    assert (found.hours, found.hours_expected, found.outside_hours) == (1, 31 * 24, 1)
    assert found.amount == pytest.approx(-25)
    assert found.invoiced is None
    items = [
        {"code": "A", "name": "Gün Öncesi Piyasası Tutarı", "amount": -100.0, "vat": -20.0},
        {"code": "B", "name": "KÜPST", "amount": -26.0, "vat": -5.2},
    ]
    session.add(
        SettlementInvoice(
            organization_id=unit.organization_id,
            party_id=desk.party.id,
            number="1",
            period=period,
            version=period,
            issued_on=now.date(),
            due_on=now.date(),
            paid=False,
            total=-151.2,
            items=items,
        )
    )
    session.commit()
    found = report.of_month(session, desk.party, period, now).deviation
    assert found
    assert found.invoiced == -26
    at = {"party_id": desk.party.id, "period": str(period)}
    assert desk.client.get("/api/settlement/report/file", params=at).status_code == 200
    # before the charge existed there is no line about it
    assert report.of_month(session, desk.party, date(2026, 3, 1), now).deviation is None
