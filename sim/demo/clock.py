# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Hours and random numbers shared by the generators."""

import hashlib
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

from gridowl.core.time import MARKET_TZ, day_start

EPOCH = date(2023, 1, 1)  # every series starts here
SEED = 2026
HOUR = timedelta(hours=1)


def rng(name: str, *key: object, seed: int = SEED) -> np.random.Generator:
    """Independent generator for a named series and key (for example a day)."""
    digest = hashlib.blake2b("|".join(map(str, (seed, name, *key))).encode(), digest_size=8)
    return np.random.default_rng(int.from_bytes(digest.digest()))


def days_until(end: date) -> list[date]:
    """All days from the epoch up to and including `end`."""
    return [EPOCH + timedelta(days=i) for i in range((end - EPOCH).days + 1)]


def hours_until(end: date) -> pd.DatetimeIndex:
    """UTC hour starts of all market days from the epoch up to and including `end`."""
    return pd.date_range(
        day_start(EPOCH), day_start(end + timedelta(days=1)), freq="h", inclusive="left"
    )


def local(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    return index.tz_convert(str(MARKET_TZ))


def daily_noise(name: str, end: date, *, memory: float = 0.0, seed: int = SEED) -> np.ndarray:
    """One standard normal value per day; with memory, an AR(1) series of unit variance."""
    shocks = np.array([rng(name, day, seed=seed).standard_normal() for day in days_until(end)])
    values = np.empty_like(shocks)
    last = 0.0
    for i, shock in enumerate(shocks):
        last = memory * last + np.sqrt(1 - memory**2) * shock
        values[i] = last
    return values


def hourly_noise(name: str, end: date, *, seed: int = SEED) -> np.ndarray:
    """24 standard normal values per day."""
    return np.concatenate(
        [rng(name, "h", day, seed=seed).standard_normal(24) for day in days_until(end)]
    )


def between(frame: pd.DataFrame, start: datetime, end: datetime) -> pd.DataFrame:
    """Rows with start <= hour < end."""
    return frame.loc[(frame.index >= pd.Timestamp(start)) & (frame.index < pd.Timestamp(end))]
