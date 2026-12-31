# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Matching results of past days: the demo participant bought what it used a week earlier."""

from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from gridowl.connectors.base import MarketPrice, MatchedHour
from gridowl.connectors.models import ConnectorAccount
from gridowl.core.models import User
from gridowl.core.time import day_start
from gridowl.market import service as market
from gridowl.market.models import Series
from gridowl.metering.models import SettlementUnit
from gridowl.offers import given, results
from gridowl.offers.lots import to_lots
from sim.demo import consumption
from sim.demo.market import market as published

DAYS = 95  # the last three whole months
WEEK = timedelta(days=7)


def past_prices(session: Session, today: date, now: datetime) -> None:
    """Prices as their jobs would have fetched them, where no simulator runs yet."""
    first = day_start(today - timedelta(days=DAYS))
    frame = published(first, day_start(today))
    hours = [stamp.to_pydatetime() for stamp in pd.DatetimeIndex(frame.index)]
    for series, column in (
        (Series.PTF, "ptf"),
        (Series.SMF, "smf"),
        (Series.DIRECTION, "direction"),
    ):
        values = [
            MarketPrice(hour, float(value), final=True)
            for hour, value in zip(hours, frame[column], strict=True)
        ]
        market.store(session, series, values, now)


def purchases(start: datetime, end: datetime) -> pd.Series:
    """Lots bought for start <= hour < end."""
    used = pd.concat(
        [
            consumption.consumption(meter.meter_id, start - WEEK, end - WEEK)["consumption_kwh"]
            for meter in consumption.METERS
        ],
        axis=1,
    ).sum(axis=1)
    lots = [to_lots(kwh / 1000) for kwh in used.to_numpy(dtype=np.float64).tolist()]
    return pd.Series(lots, index=pd.DatetimeIndex(used.index) + WEEK)


def give(session: Session, unit: SettlementUnit, user: User, today: date, days: int) -> None:
    """What the demo participant offered without gridowl, in the last days."""
    for n in range(1, days + 1):
        day = today - timedelta(days=n)
        lots = purchases(day_start(day), day_start(day + timedelta(days=1)))
        given.put(session, unit, day, [int(value) for value in lots.tolist()], user)


def trade(session: Session, account: ConnectorAccount, today: date, now: datetime) -> int:
    """Hours stored. The account only says for whom."""
    stored = 0
    for n in range(1, DAYS + 1):
        day = today - timedelta(days=n)
        start, end = day_start(day), day_start(day + timedelta(days=1))
        lots, prices = purchases(start, end), published(start, end)["ptf"]
        found = [
            MatchedHour(period, int(quantity), float(price))
            for period, (quantity, price) in enumerate(zip(lots, prices, strict=True), start=1)
        ]
        stored += results.store(session, account, day, found, now)[0]
    return stored
