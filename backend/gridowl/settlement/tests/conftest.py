# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.connectors.base import MarketPrice, SystemDirection
from gridowl.core.models import Role, User
from gridowl.core.time import day_hours, utc_now
from gridowl.market import service as market
from gridowl.market.models import Series
from gridowl.metering import readings
from gridowl.metering.models import (
    Direction,
    Meter,
    Party,
    Quality,
    ReadingSource,
    SettlementUnit,
)
from gridowl.metering.readings import HourValue
from gridowl.offers.models import OfferResult

DAY = date(2026, 3, 10)
HOURS = day_hours(DAY)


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
        signs = {
            SystemDirection.DEFICIT: -1,
            SystemDirection.BALANCED: 0,
            SystemDirection.SURPLUS: 1,
        }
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
