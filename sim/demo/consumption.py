# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Hourly consumption of the demo portfolio: five meters of commercial sites, in kWh."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import lru_cache

import numpy as np
import pandas as pd

from gridowl.core.time import day_start, market_day_period
from sim.demo import weather
from sim.demo.calendar import is_weekend, opening_share
from sim.demo.clock import EPOCH, between, daily_noise, hourly_noise, hours_until, local, rng


@dataclass(frozen=True)
class DemoMeter:
    meter_id: str
    name: str
    night_kwh: float  # load that never stops
    open_kwh: float  # extra load during opening hours
    opens: float
    closes: float
    cooling: float  # share of the open load added per °C above 21
    heating: float  # share added per °C below 13
    weekend: float  # opening-hours load at the weekend, 1 = as on weekdays
    late: float  # probability that a day's readings arrive late


METERS = [
    DemoMeter("90000001", "Demo Mall", 620, 1650, 9.5, 22, 0.048, 0.022, 1.12, 0.02),
    DemoMeter("90000002", "Demo Outlet", 260, 700, 10, 21.5, 0.042, 0.026, 1.18, 0.03),
    DemoMeter("90000003", "Demo Hypermarket", 340, 420, 8, 22, 0.030, 0.012, 1.05, 0.06),
    DemoMeter("90000004", "Demo Office Park", 150, 640, 7.5, 18.5, 0.054, 0.038, 0.25, 0.03),
    DemoMeter("90000005", "Demo Cold Store", 410, 180, 6, 18, 0.060, 0.0, 0.80, 0.08),
]
YEARLY_GROWTH = 0.035
USUAL_DELAY = timedelta(hours=2)


def meter(meter_id: str) -> DemoMeter:
    return next(m for m in METERS if m.meter_id == meter_id)


def _step(hours: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-3 * hours))


@lru_cache(maxsize=16)
def _series(meter_id: str, end: date) -> pd.DataFrame:
    m = meter(meter_id)
    index = hours_until(end)
    clock = local(index)
    middle = clock.hour.to_numpy() + 0.5
    days = [stamp.date() for stamp in clock[::24]]
    # soft step: staff arrive before opening and leave after closing
    open_step = 1 / (1 + np.exp(-3 * (middle - m.opens))) - 1 / (
        1 + np.exp(-3 * (middle - m.closes))
    )
    afternoon = 1 + 0.12 * np.exp(-(((middle - 17) / 3.5) ** 2))
    business = np.repeat(
        [opening_share(d) * (m.weekend if is_weekend(d) else 1.0) for d in days], 24
    )
    air = weather.archive(index[0].to_pydatetime(), day_start(end + timedelta(days=1)))
    temperature = air["temperature_2m"].ewm(span=6).mean().to_numpy()  # buildings react slowly
    climate = (
        1
        + m.cooling * np.clip(temperature - 21, 0, 16)
        + m.heating * np.clip(13 - temperature, 0, 20)
    )
    years = (index - index[0]).total_seconds().to_numpy() / (365.25 * 86400)
    level = np.exp(
        np.log1p(YEARLY_GROWTH) * years
        + 0.02 * np.repeat(daily_noise(f"load-{meter_id}", end, memory=0.6), 24)
        + 0.015 * hourly_noise(f"load-{meter_id}", end)
    )
    night = m.night_kwh * (1 + 0.35 * (climate - 1))
    load = level * (night + m.open_kwh * open_step * afternoon * business * climate)
    return pd.DataFrame({"consumption_kwh": load.round(3)}, index=index)


def consumption(meter_id: str, start: datetime, end: datetime) -> pd.DataFrame:
    """What the meter measured for start <= hour < end, whether or not it has arrived yet."""
    return between(_series(meter_id, date(max(end.year, EPOCH.year) + 1, 12, 31)), start, end)


def arrival_delay(meter_id: str, day: date) -> timedelta:
    """How long after each hour of a day its reading reaches the portal."""
    draw = rng(f"late-{meter_id}", day)
    if draw.random() < meter(meter_id).late:
        return timedelta(hours=int(draw.integers(20, 60)))
    return USUAL_DELAY


def arrived(meter_id: str, start: datetime, end: datetime, now: datetime) -> pd.DataFrame:
    """The part of `consumption` that the portal shows at `now`."""
    frame = consumption(meter_id, start, min(end, now) if min(end, now) > start else start)
    keep = [
        stamp.to_pydatetime()
        + timedelta(hours=1)
        + arrival_delay(meter_id, market_day_period(stamp.to_pydatetime())[0])
        <= now
        for stamp in pd.DatetimeIndex(frame.index)
    ]
    return frame.loc[keep]
