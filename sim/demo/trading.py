# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Matching results of past days: the demo participant bought what it used a week earlier."""

from datetime import date, datetime, timedelta

import pandas as pd
from sqlalchemy.orm import Session

from gridowl.connectors.base import MarketPrice, MatchedHour
from gridowl.connectors.models import ConnectorAccount
from gridowl.core.time import day_hours, day_start
from gridowl.market import service as market
from gridowl.market.models import Series
from gridowl.metering.models import Party
from gridowl.offers import results
from gridowl.offers.lots import to_lots
from gridowl.settlement import imbalance
from sim.demo.market import market as published

DAYS = 62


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


def trade(session: Session, account: ConnectorAccount, today: date, now: datetime) -> int:
    """Hours stored. The account only says for whom."""
    party = session.get_one(Party, account.party_id)
    week, stored = timedelta(days=7), 0
    first, last = today - timedelta(days=DAYS), today - timedelta(days=1)
    earlier = {
        row.hour: row.metered_mwh
        for day in imbalance.of_days(session, party, first - week, last - week)
        for row in day.hours
    }
    for n in range(DAYS):
        day = first + n * timedelta(days=1)
        hours = day_hours(day)
        prices = market.hours(session, hours)
        used = [earlier.get(hour - week) for hour in hours]
        found = [
            MatchedHour(i, to_lots(-mwh), price.ptf)
            for i, (mwh, price) in enumerate(zip(used, prices, strict=True), start=1)
            if mwh is not None and price.ptf is not None
        ]
        stored += results.store(session, account, day, found, now)[0]
    return stored
