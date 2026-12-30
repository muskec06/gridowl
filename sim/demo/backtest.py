# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The demo portfolio as a backtest source, straight from the generators: no database needed."""

from datetime import date, datetime, timedelta

import pandas as pd

from gridowl.core.time import day_start, market_day_period
from gridowl.forecast.calendar import built_in
from gridowl.forecast.data import UnitData
from gridowl.forecast.features import make_inputs
from gridowl.forecast.models import DayType
from gridowl.weather.service import ARCHIVE_DELAY
from sim.demo import weather
from sim.demo.consumption import METERS, USUAL_DELAY, consumption

DAY = timedelta(days=1)


def demo_source(first: date, last: date, moment: datetime) -> UnitData:
    """Readings arrive on time here; late ones are the subject of other tests."""
    start, end = day_start(first), day_start(last + DAY)
    known_until = moment.replace(minute=0, second=0, microsecond=0) - USUAL_DELAY
    until = max(start, min(end, known_until))
    series = [consumption(meter.meter_id, start, until)["consumption_kwh"] for meter in METERS]
    load = pd.concat(series, axis=1).sum(axis=1) / 1000
    published = max(start, min(end, moment - ARCHIVE_DELAY))
    air = weather.archive(start, published)
    if published < end:
        issued = day_start(market_day_period(moment)[0])
        air = pd.concat([air, weather.forecast(issued, published, end)])
    days = [first + n * DAY for n in range((last - first).days + 1)]
    types = {day: found.type if (found := built_in(day)) else DayType.NORMAL for day in days}
    inputs = make_inputs(load, known_until, air, types, first, last)
    return UnitData(inputs, pd.DataFrame({"mwh": load, "filled": 0.0}), known_until)
