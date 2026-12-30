# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Model inputs for a delivery day, from nothing but what was known at issue time.

Everything about consumption hangs on the anchor: the market day of the first hour that is not
known yet. Whole days before the anchor are used, and of the anchor day itself only its first
hours. The same code serves training, backtest and the daily run.
"""

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from gridowl.connectors.base import WEATHER_VARIABLES
from gridowl.core.time import day_start, market_day_period
from gridowl.forecast.models import DayType

Array = NDArray[np.float64]
DAY = timedelta(days=1)
VERSION = "1"  # changes with the list or the meaning of the features
HISTORY_DAYS = 15  # days before the anchor that the features reach back
MAX_HORIZON = 6
NIGHT = 7  # hours 00-06
# ordered by how far the day is from a normal one
_CLOSED = {
    DayType.NORMAL: 0,
    DayType.BRIDGE: 1,
    DayType.EVE: 2,
    DayType.FIXED: 3,
    DayType.RELIGIOUS: 4,
    DayType.NEW_YEAR: 5,
    DayType.FIRST_DAY: 6,
}


@dataclass(frozen=True)
class Inputs:
    """Hourly series that start at the same market day, as days × 24 hours."""

    first: date
    load: Array  # MWh, NaN where unknown
    known_hours: int  # hours from the start of `first` whose readings were due
    weather: Mapping[str, Array]
    day_types: Sequence[DayType]


def _grid(series: pd.Series, first: date, days: int) -> Array:
    index = pd.date_range(day_start(first), periods=days * 24, freq="h")
    return series.reindex(index).to_numpy(dtype=np.float64, copy=True).reshape(days, 24)


def make_inputs(
    load: pd.Series,
    known_until: datetime,
    weather: pd.DataFrame,
    day_types: Mapping[date, DayType],
    first: date,
    last: date,
) -> Inputs:
    """Arrange hourly series (UTC index) for the market days first..last."""
    days = (last - first).days + 1
    known = int((known_until - day_start(first)) / timedelta(hours=1))
    grid = _grid(load, first, days)
    grid.reshape(-1)[max(known, 0) :] = np.nan  # whatever the caller passed
    return Inputs(
        first,
        grid,
        known,
        {name: _grid(weather[name], first, days) for name in WEATHER_VARIABLES},
        [day_types[first + n * DAY] for n in range(days)],
    )


def _mean(values: Array, axis: int) -> Array:
    """Mean of the known values; NaN without a warning when there is none."""
    known = ~np.isnan(values)
    count = known.sum(axis=axis)
    total = np.where(known, values, 0.0).sum(axis=axis)
    return np.divide(total, count, out=np.full(total.shape, np.nan), where=count > 0)


def _pick(grid: Array, days: NDArray[np.int64]) -> Array:
    """Rows of the days; NaN for days outside the grid."""
    inside = (days >= 0) & (days < len(grid))
    rows = grid[np.where(inside, days, 0)]
    rows[~inside] = np.nan
    return rows


def _rolling(grid: Array, hours: int) -> Array:
    flat = pd.Series(grid.reshape(-1))
    return flat.rolling(hours, min_periods=hours // 2).mean().to_numpy().reshape(grid.shape)


def _calendar(inputs: Inputs, target: NDArray[np.int64]) -> dict[str, Array]:
    days = [inputs.first + int(n) * DAY for n in target]
    angle = np.array([2 * np.pi * day.timetuple().tm_yday / 365.25 for day in days])
    # one day more on both sides, so that a neighbour outside counts as normal
    closed = np.array([0.0, *(_CLOSED[t] for t in inputs.day_types), 0.0])
    holiday = np.array([0.0, *(float(t.is_holiday) for t in inputs.day_types), 0.0])
    at = np.clip(target + 1, 0, len(closed) - 1)
    return {
        "weekday": np.array([float(day.weekday()) for day in days]),
        "year_sin": np.sin(angle),
        "year_cos": np.cos(angle),
        "day_type": closed[at],
        "holiday": holiday[at],
        "holiday_before": holiday[np.maximum(at - 1, 0)],
        "holiday_after": holiday[np.minimum(at + 1, len(holiday) - 1)],
        "week_ago_holiday": holiday[np.maximum(at - 7, 0)],
    }


def _weather(inputs: Inputs, target: NDArray[np.int64]) -> dict[str, Array]:
    rows = {name: _pick(grid, target) for name, grid in inputs.weather.items()}
    temperature = inputs.weather["temperature_2m"]
    now = rows["temperature_2m"]
    return rows | {
        "temperature_24h": _pick(_rolling(temperature, 24), target),
        "temperature_72h": _pick(_rolling(temperature, 72), target),
        "temperature_max": np.repeat(now.max(axis=1, keepdims=True), 24, axis=1),
        "temperature_min": np.repeat(now.min(axis=1, keepdims=True), 24, axis=1),
        "cooling": np.clip(now - 20, 0, None),
        "heating": np.clip(14 - now, 0, None),
        "temperature_vs_2_days": now - _pick(temperature, target - 2),
        "temperature_vs_week": now - _pick(temperature, target - 7),
    }


def _load(
    inputs: Inputs, target: NDArray[np.int64], anchor: NDArray[np.int64], first_hours: int
) -> tuple[dict[str, Array], dict[str, Array]]:
    """By hour, and by day."""
    load = inputs.load
    week = np.stack([_pick(load, anchor - n) for n in range(1, 8)])
    mean = _mean(week, axis=0)
    holiday = np.array([[float(t.is_holiday)] for t in inputs.day_types])
    by_hour = {
        "load_day_1": week[0],
        "load_day_2": week[1],
        # only days before the anchor: a farther target gets no value instead of a peek
        "load_week_ago": _pick(load, np.where(target - 7 < anchor, target - 7, -1)),
        "load_2_weeks_ago": _pick(load, np.where(target - 14 < anchor, target - 14, -1)),
        "load_week_mean": mean,
        "load_week_max": np.where(np.isnan(week), -np.inf, week).max(axis=0),
        "load_week_min": np.where(np.isnan(week), np.inf, week).min(axis=0),
    }
    for name in ("load_week_max", "load_week_min"):
        by_hour[name] = np.where(np.isinf(by_hour[name]), np.nan, by_hour[name])
    # the anchor's night so far against the same hours of the day before
    hours = min(first_hours, NIGHT)
    night_before = _mean(week[0][:, :NIGHT], axis=1)
    if hours > 0:
        so_far = _mean(_pick(load, anchor)[:, :hours], axis=1)
        ratio = so_far / _mean(week[0][:, :hours], axis=1)
    else:
        ratio = np.full(len(anchor), np.nan)
    by_day = {
        "mean_day_1": _mean(week[0], axis=1),
        "mean_day_2": _mean(week[1], axis=1),
        "mean_week": _mean(mean, axis=1),
        "night": night_before * ratio,
        "night_before": night_before,
        "night_ratio": ratio,
        "holiday_day_1": _pick(holiday, anchor - 1)[:, 0],
        "holidays_in_week": np.stack([_pick(holiday, anchor - n)[:, 0] for n in range(1, 8)]).sum(
            0
        ),
        "horizon": (target - anchor).astype(np.float64),
    }
    return by_hour, by_day


def build(
    inputs: Inputs, targets: Sequence[date], anchors: Sequence[date], hours: int
) -> pd.DataFrame:
    """24 rows per (target day, anchor day); `hours` of the anchor days are known.

    The index is the UTC hour. Raises ValueError where a feature would need unknown readings.
    """
    target = np.array([(day - inputs.first).days for day in targets], dtype=np.int64)
    anchor = np.array([(day - inputs.first).days for day in anchors], dtype=np.int64)
    if len(anchor) and int(anchor.max()) * 24 + hours > inputs.known_hours:
        raise ValueError("an anchor day after the known readings")
    if np.any(target < anchor) or np.any(target - anchor > MAX_HORIZON):
        raise ValueError("target day out of reach of the anchor day")
    by_hour, by_day = _load(inputs, target, anchor, hours)
    by_day |= _calendar(inputs, target)
    by_hour |= _weather(inputs, target)
    by_hour["hour"] = np.tile(np.arange(24.0), (len(target), 1))
    columns = {name: values.reshape(-1) for name, values in by_hour.items()}
    columns |= {name: np.repeat(values, 24) for name, values in by_day.items()}
    starts = pd.DatetimeIndex([day_start(day) for day in targets])
    index = starts.repeat(24) + pd.to_timedelta(np.tile(np.arange(24), len(targets)), unit="h")
    return pd.DataFrame(columns, index=index)[FEATURES]


FEATURES = [
    "hour", "weekday", "year_sin", "year_cos", "horizon",
    "day_type", "holiday", "holiday_before", "holiday_after", "week_ago_holiday",
    "holiday_day_1", "holidays_in_week",
    *WEATHER_VARIABLES,
    "temperature_24h", "temperature_72h", "temperature_max", "temperature_min",
    "cooling", "heating", "temperature_vs_2_days", "temperature_vs_week",
    "load_day_1", "load_day_2", "load_week_ago", "load_2_weeks_ago",
    "load_week_mean", "load_week_max", "load_week_min",
    "mean_day_1", "mean_day_2", "mean_week", "night", "night_before", "night_ratio",
]  # fmt: skip


def anchor_of(known_until: datetime) -> tuple[date, int]:
    """Anchor day and how many of its hours are known."""
    day, period = market_day_period(known_until)
    return day, period - 1


def digest(features: pd.DataFrame) -> str:
    """Hash of the exact model input: the same inputs give the same forecast."""
    h = hashlib.sha256(f"{VERSION}:{','.join(features.columns)}".encode())
    h.update(pd.DatetimeIndex(features.index).as_unit("s").asi8.tobytes())
    h.update(features.to_numpy(dtype=np.float64).tobytes())
    return h.hexdigest()
