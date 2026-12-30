# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.connectors.base import MarketPrice, Regulation, SystemDirection
from gridowl.core.models import Role, User
from gridowl.core.time import day_hours, utc_now
from gridowl.market import service as market
from gridowl.market.models import Series
from gridowl.metering import readings
from gridowl.metering.models import (
    Direction,
    LicenseType,
    Meter,
    Party,
    Plant,
    Quality,
    ReadingSource,
    SettlementUnit,
    Technology,
)
from gridowl.metering.readings import HourValue
from gridowl.offers.models import Offer, OfferHour, OfferResult, OfferSource, OfferState
from gridowl.schedules.models import UnitInstruction
from gridowl.settlement.imbalance_price import price
from gridowl.settlement.models import SettledMeter, SettledReading, Settlement

DAY = date(2026, 3, 10)
HOURS = day_hours(DAY)
DEFICIT, BALANCED, SURPLUS = (
    SystemDirection.DEFICIT,
    SystemDirection.BALANCED,
    SystemDirection.SURPLUS,
)


@pytest.mark.parametrize(
    ("day", "surplus", "ptf", "smf", "direction", "worth"),
    [
        # 6 % when the participant makes the state of the system worse, else 3 %
        (DAY, False, 2000, 2500, DEFICIT, 2650),
        (DAY, True, 2000, 2500, DEFICIT, 1940),
        (DAY, False, 2000, 1500, SURPLUS, 2060),
        (DAY, True, 2000, 1500, SURPLUS, 1410),
        (DAY, False, 2000, 2000, BALANCED, 2060),
        (DAY, True, 2000, 2000, BALANCED, 1940),
        # below V a shortage costs V and a surplus costs B
        (DAY, False, 100, 50, SURPLUS, 154.5),
        (DAY, True, 100, 50, SURPLUS, -106),
        (DAY, True, 150, 150, BALANCED, 145.5),
        (date(2026, 10, 31), True, 120, 110, SURPLUS, -106),
        (date(2026, 11, 1), True, 120, 110, SURPLUS, 103.4),
        (date(2026, 11, 1), False, 50, 0, SURPLUS, 103),
        # at the highest price of the market 5 % more
        (DAY, False, 3400, 3000, DEFICIT, 3784.2),
        (date(2026, 4, 3), False, 3000, 3400, DEFICIT, 3784.2),
        (date(2026, 4, 4), False, 3000, 3400, DEFICIT, 3604),
        (date(2026, 4, 4), False, 4500, 3400, SURPLUS, 4866.75),
        (date(2027, 1, 1), False, 4500, 3400, DEFICIT, 4770),
        (date(2027, 1, 1), False, 7500, 6000, DEFICIT, 8347.5),
        (date(2027, 1, 1), True, 7500, 6000, DEFICIT, 5820),
        (date(2025, 12, 31), False, 2000, 2500, DEFICIT, None),
    ],
)
def test_the_price_of_the_regulation(
    day: date,
    surplus: bool,
    ptf: float,
    smf: float,
    direction: SystemDirection,
    worth: float | None,
) -> None:
    found = price(day, surplus=surplus, ptf=ptf, smf=smf, direction=direction)
    assert found == (None if worth is None else pytest.approx(worth))


class Desk:
    """A participant with units, meters and traded lots."""

    def __init__(self, session: Session, client: TestClient, user: User) -> None:
        self.session, self.client, self.user = session, client, user
        self.party = Party(organization_id=user.organization_id, name="P")
        session.add(self.party)
        session.flush()

    def unit(self, name: str, direction: Direction, mwh: list[float | None]) -> SettlementUnit:
        own = self.user.organization_id
        unit = SettlementUnit(
            organization_id=own, party_id=self.party.id, name=name, direction=direction
        )
        self.session.add(unit)
        self.session.flush()
        meter = Meter(
            organization_id=own,
            name=name,
            external_id=name,
            code=f"EIC-{name}",
            kind=direction,
            source=ReadingSource.EXCEL,
            settlement_unit_id=unit.id,
        )
        self.session.add(meter)
        self.session.flush()
        consumes = direction is Direction.CONSUMPTION
        rows = [
            HourValue(hour, v if consumes else None, None if consumes else v, Quality.MEASURED)
            for hour, v in zip(HOURS, mwh, strict=False)
        ]
        readings.store(self.session, meter, rows, "excel")
        self.session.commit()
        return unit

    def result(self, *lots: int) -> None:
        for hour, quantity in zip(HOURS, lots, strict=False):
            self.session.add(
                OfferResult(
                    organization_id=self.user.organization_id,
                    party_id=self.party.id,
                    hour=hour,
                    version=1,
                    current=True,
                    lots=quantity,
                    price=1.0,
                    received_at=utc_now(),
                )
            )
        self.session.commit()

    def prices(self, *rows: tuple[float, float, SystemDirection], final: bool = True) -> None:
        signs = {DEFICIT: -1, BALANCED: 0, SURPLUS: 1}
        columns = (
            (Series.PTF, [row[0] for row in rows]),
            (Series.SMF, [row[1] for row in rows]),
            (Series.DIRECTION, [signs[row[2]] for row in rows]),
        )
        for series, values in columns:
            found = [MarketPrice(h, v, final) for h, v in zip(HOURS, values, strict=False)]
            market.store(self.session, series, found, utc_now())
        self.session.commit()

    def ask(self, path: str) -> Any:
        at = {"party_id": self.party.id, "day": str(DAY)}
        answer = self.client.get(f"/api/settlement/imbalance/{path}", params=at)
        assert answer.status_code == 200, answer.text
        return answer.json()

    def day(self) -> dict[str, Any]:
        return self.ask("month")[-1]


@pytest.fixture
def desk(session: Session, client: TestClient, sign_in: SignIn) -> Desk:
    return Desk(session, client, sign_in(Role.ADMIN))


def _near(row: dict[str, Any], **values: float | None) -> None:
    for name, value in values.items():
        assert row[name] == (None if value is None else pytest.approx(value)), name


def test_a_supplier(desk: Desk) -> None:
    desk.unit("S", Direction.CONSUMPTION, [12.0, 9.5, 10.0, 10.0, None])
    desk.result(100, 100, 100, 100, 100)
    desk.prices((2000, 2500, DEFICIT), (2000, 1500, SURPLUS), (2000, 2000, BALANCED), final=False)
    hours = desk.ask("day")
    # 2 MWh short at 2650 instead of 2000
    _near(hours[0], imbalance_mwh=-2, price=2650, amount=-5300, cost=1300)
    # half a MWh too much for 1410 instead of 2000
    _near(hours[1], imbalance_mwh=0.5, price=1410, amount=705, cost=295)
    _near(hours[2], imbalance_mwh=0, price=None, amount=0, cost=0)
    _near(hours[3], imbalance_mwh=0, amount=0)
    _near(hours[4], matched_mwh=10, metered_mwh=None, imbalance_mwh=None, amount=None)
    _near(hours[5], matched_mwh=None, amount=None)
    day = desk.day()
    _near(day, hours=4, surplus_mwh=0.5, shortage_mwh=2, amount=-4595, cost=1595, metered_mwh=41.5)
    assert (day["from_offers"], day["provisional"], day["approved_hours"]) == (False, True, 0)
    assert len(desk.ask("month")) == DAY.day


def test_a_generator_with_an_instruction(desk: Desk, session: Session) -> None:
    unit = desk.unit("G", Direction.GENERATION, [5.0, 6.0, 4.0])
    desk.result(-50, -50, -50)
    desk.prices(*[(2000.0, 2500.0, DEFICIT)] * 3)
    session.add(
        UnitInstruction(
            organization_id=unit.organization_id,
            settlement_unit_id=unit.id,
            number="1",
            version=1,
            current=True,
            regulation=Regulation.UP,
            start_at=HOURS[1],
            end_at=HOURS[1] + timedelta(minutes=30),
            megawatts=2.0,
            received_at=utc_now(),
        )
    )
    session.commit()
    hours = desk.ask("day")
    assert [hour["imbalance_mwh"] for hour in hours[:3]] == [0, 0, -1]
    assert hours[1]["instructed_mwh"] == 1  # the energy that was asked for is no imbalance
    _near(hours[2], amount=-2650, cost=650)


def _offer(desk: Desk, unit: SettlementUnit, lots: int) -> None:
    desk.session.add(
        Offer(
            organization_id=unit.organization_id,
            settlement_unit_id=unit.id,
            day=DAY,
            version=1,
            state=OfferState.APPROVED,
            source=OfferSource.MANUAL,
            approved_by_id=desk.user.id,
            approved_at=utc_now(),
            hours=[OfferHour(hour=hour, lots=lots) for hour in HOURS],
        )
    )
    desk.session.commit()


def test_units_net_and_offers_stand_in(desk: Desk, session: Session) -> None:
    supply = desk.unit("S", Direction.CONSUMPTION, [10.0])
    plant = desk.unit("G", Direction.GENERATION, [5.0])
    desk.prices((2000, 2500, DEFICIT))
    _offer(desk, supply, 90)
    day = desk.day()
    assert (day["from_offers"], day["lacking"], day["hours"]) == (True, ["G"], 0)
    _offer(desk, plant, 40)
    day = desk.day()
    assert (day["lacking"], day["hours"]) == ([], 1)
    # bought 9 of 10, sold 4 of 5: one unit lacks what the other has too much
    _near(desk.ask("day")[0], matched_mwh=5, metered_mwh=-5, imbalance_mwh=0, amount=0)

    session.add(
        Plant(
            organization_id=plant.organization_id,
            name="G",
            technology=Technology.SOLAR,
            license_type=LicenseType.UNLICENSED,
            installed_mw=1.0,
            schedule_notification=False,
            settlement_unit_id=plant.id,
        )
    )
    session.commit()  # an unlicensed plant is not offered and is left out
    _near(desk.ask("day")[0], matched_mwh=9, metered_mwh=-10, imbalance_mwh=-1)


def test_approved_energy_takes_the_place_of_the_readings(desk: Desk, session: Session) -> None:
    desk.unit("S", Direction.CONSUMPTION, [10.0, 10.0])
    desk.result(100, 100)
    desk.prices((2000, 2500, DEFICIT), (2000, 2500, DEFICIT))
    month = DAY.replace(day=1)
    now: Callable[[], datetime] = utc_now
    settlement = Settlement(
        organization_id=desk.user.organization_id,
        party_id=desk.party.id,
        period=month,
        version=month,
        published_at=now(),
        received_at=now(),
    )
    session.add(settlement)
    session.flush()
    meter = SettledMeter(settlement_id=settlement.id, code="EIC-S", read=True)
    session.add(meter)
    session.flush()
    session.add(
        SettledReading(
            settled_meter_id=meter.id,
            hour=HOURS[0],
            consumption_mwh=10.4,
            generation_mwh=0.0,
            settled_consumption_mwh=10.5,
            settled_generation_mwh=0.0,
        )
    )
    session.commit()
    hours = desk.ask("day")
    _near(hours[0], metered_mwh=-10.5, imbalance_mwh=-0.5, cost=325)
    assert (hours[0]["approved"], hours[1]["approved"]) == (True, False)
    assert desk.day()["approved_hours"] == 1


def test_whose_imbalance(desk: Desk) -> None:
    def names() -> list[str]:
        answer = desk.client.get("/api/settlement/imbalance/participants", params={"day": str(DAY)})
        return [row["name"] for row in answer.json()]

    assert names() == []
    desk.unit("S", Direction.CONSUMPTION, [])
    assert names() == ["P"]
