# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Hourly demo prices: PTF, SMF and the direction of the system. Invented, not real prices."""

from datetime import date, datetime
from functools import lru_cache

import numpy as np
import pandas as pd

from sim.demo.clock import EPOCH, between, daily_noise, hourly_noise, hours_until, local

TOP = 3400.0  # no demo price is above it, TRY/MWh
# highest price an offer may name, from a delivery day on
LIMITS = [(date(2026, 1, 1), 3400.0), (date(2026, 4, 4), 4500.0), (date(2027, 1, 1), 7500.0)]
# night, morning rise, midday dip of the solar plants, evening peak
NIGHT_AND_MORNING = [1.0, 0.92, 0.86, 0.83, 0.82, 0.85, 0.92, 1.0, 1.05, 1.0, 0.93, 0.87]
AFTERNOON_AND_EVENING = [0.83, 0.82, 0.86, 0.95, 1.08, 1.18, 1.25, 1.27, 1.24, 1.18, 1.11, 1.05]
SHAPE = np.array([*NIGHT_AND_MORNING, *AFTERNOON_AND_EVENING])
DIRECTIONS = {-1: "Enerji Açığı", 0: "Dengede", 1: "Enerji Fazlası"}


def limit(day: date) -> float:
    return [top for first, top in LIMITS if first <= max(day, LIMITS[0][0])][-1]


@lru_cache(maxsize=4)
def _series(end: date) -> pd.DataFrame:
    index = hours_until(end)
    clock = local(index)
    level = 2350 + 330 * np.repeat(daily_noise("price", end, memory=0.85), 24)
    weekend = np.where(clock.day_of_week.to_numpy() >= 5, 0.88, 1.0)
    noise = 1 + 0.025 * hourly_noise("price", end)
    ptf = np.clip(level * weekend * SHAPE[clock.hour.to_numpy()] * noise, 0, TOP).round(2)
    # the balance drifts within a day; a lack of energy lifts SMF above PTF
    push = hourly_noise("balance", end)
    balance = np.convolve(push, [0.5, 0.35, 0.25], mode="full")[: len(push)]
    direction = np.where(np.abs(balance) < 0.08, 0, np.sign(balance)).astype(int)
    smf = np.where(direction == 0, ptf, np.clip(ptf - balance * 420, 0, TOP).round(2))
    # now and then a price is wrong at first
    slip = hourly_noise("slip", end)
    return pd.DataFrame(
        {
            "ptf": ptf,
            "first_ptf": np.where(slip > 2.0, (ptf * 0.97).round(2), ptf),
            "smf": smf,
            "first_smf": np.where(slip < -2.0, ptf, smf),
            "direction": direction,
        },
        index=index,
    )


def market(start: datetime, end: datetime) -> pd.DataFrame:
    """Final and first published values for start <= hour < end."""
    return between(_series(date(max(end.year, EPOCH.year) + 1, 12, 31)), start, end)
