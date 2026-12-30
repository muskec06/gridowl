# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The demo portfolio with a few months of history, for tests that train or forecast."""

from datetime import date, timedelta

import pandas as pd
import pytest
from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.core.models import User
from gridowl.core.time import day_start
from gridowl.metering import readings
from gridowl.metering.models import Meter, Quality, SettlementUnit
from gridowl.metering.readings import HourValue
from gridowl.settings import Settings
from gridowl.weather.models import WeatherActual
from sim.demo import consumption, weather
from sim.demo.seed import seed_master_data

DAY = timedelta(days=1)
FIRST, TODAY = date(2025, 11, 1), date(2026, 3, 15)
NOW = day_start(TODAY) + timedelta(hours=4)


@pytest.fixture
def user(sign_in: SignIn) -> User:
    return sign_in()


@pytest.fixture
def demo_unit(session: Session, user: User, settings: Settings) -> SettlementUnit:
    """The demo portfolio, reduced to two meters, with four and a half months of history."""
    seed_master_data(session, user, settings)
    start, end = day_start(FIRST), day_start(TODAY)
    for meter in session.scalars(select(Meter).where(Meter.id <= 5)).all():
        if meter.id > 2:
            meter.active = False
            continue
        frame = consumption.consumption(meter.external_id, start, end)
        stamps = pd.DatetimeIndex(frame.index)
        values = [
            HourValue(stamp.to_pydatetime(), kwh / 1000, 0.0, Quality.MEASURED)
            for stamp, kwh in zip(stamps, frame["consumption_kwh"], strict=True)
        ]
        readings.store(session, meter, values, "excel")
    air = weather.archive(start, end)
    rows = [
        {
            "site_id": 1,
            "hour": stamp.to_pydatetime(),
            "received_at": NOW,
            **{str(k): v for k, v in values.items()},
        }
        for stamp, values in zip(pd.DatetimeIndex(air.index), air.to_dict("records"), strict=True)
    ]
    session.execute(insert(WeatherActual), rows)
    session.commit()
    return session.scalars(
        select(SettlementUnit).where(SettlementUnit.name == "Demo Portfolio")
    ).one()
