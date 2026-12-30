# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.connectors.base import MarketPrice
from gridowl.core.models import Organization, Role
from gridowl.core.time import day_hours, utc_now
from gridowl.market import service as market
from gridowl.market.models import Series
from gridowl.metering.models import (
    Direction,
    LicenseType,
    Meter,
    Plant,
    Quality,
    ReadingSource,
    Technology,
)
from gridowl.metering.readings import HourValue, store

DAY = date(2026, 3, 10)


@pytest.fixture
def plant(session: Session, organization: Organization) -> Plant:
    own = organization.id
    meter = Meter(
        organization_id=own,
        name="Mill",
        external_id="m-1",
        kind=Direction.GENERATION,
        source=ReadingSource.EXCEL,
    )
    session.add(meter)
    session.flush()
    row = Plant(
        organization_id=own,
        name="Mill",
        technology=Technology.HYDRO,
        license_type=LicenseType.LICENSED,
        installed_mw=6.0,
        schedule_notification=True,
        meter_id=meter.id,
    )
    session.add(row)
    session.commit()
    return row


def _read(session: Session, plant: Plant, values: list[float | None], quality: Quality) -> None:
    meter = session.get_one(Meter, plant.meter_id)
    rows = [
        HourValue(hour, None, value, quality if value is not None else Quality.MISSING)
        for hour, value in zip(day_hours(DAY), values, strict=False)
    ]
    store(session, meter, rows, "test")
    session.commit()


def _price(session: Session, values: list[float], *, final: bool = True) -> None:
    prices = [
        MarketPrice(hour, value, final) for hour, value in zip(day_hours(DAY), values, strict=False)
    ]
    market.store(session, Series.PTF, prices, utc_now())
    session.commit()


def test_only_hours_with_reading_and_price_count(
    client: TestClient, session: Session, sign_in: SignIn, plant: Plant
) -> None:
    sign_in(Role.VIEWER)

    def income() -> dict[str, object]:
        answer = client.get(f"/api/plants/{plant.id}/income", params={"day": str(DAY)})
        assert answer.status_code == 200
        return answer.json()

    nothing = {"income": None, "mwh": None, "mean_ptf": None, "hours": 0, "stand_ins": False}
    assert income() == nothing
    _read(session, plant, [1.0, 2.0, None, 4.0], Quality.MEASURED)
    assert income() == nothing
    _price(session, [100, 200, 300])
    # the third hour has no reading, the fourth no price
    assert income() == {
        "income": 500,
        "mwh": 3,
        "mean_ptf": 200,
        "hours": 2,
        "stand_ins": False,
    }


@pytest.mark.parametrize(("quality", "final"), [(Quality.FILLED, True), (Quality.MEASURED, False)])
def test_values_that_may_still_change_are_said(
    client: TestClient,
    session: Session,
    sign_in: SignIn,
    plant: Plant,
    quality: Quality,
    final: bool,
) -> None:
    sign_in(Role.VIEWER)
    _read(session, plant, [1.0], quality)
    _price(session, [100], final=final)
    answer = client.get(f"/api/plants/{plant.id}/income", params={"day": str(DAY)}).json()
    assert (answer["income"], answer["stand_ins"]) == (100, True)
