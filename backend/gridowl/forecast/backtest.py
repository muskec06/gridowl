# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Replays the daily forecast over past days with what was known at each issue time."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

import numpy as np
import pandas as pd
from numpy.typing import NDArray
from sqlalchemy.orm import Session

from gridowl.core.time import day_start, market_day_period
from gridowl.forecast import bias, ensemble, features
from gridowl.forecast.data import UnitData, collect
from gridowl.forecast.ensemble import Ensemble
from gridowl.forecast.metrics import Array, error
from gridowl.forecast.models import Backtest, DayType
from gridowl.forecast.training import HISTORY_DAYS, training_set
from gridowl.metering.models import SettlementUnit

DAY = timedelta(days=1)
ISSUE = timedelta(hours=10, minutes=30)  # the second run of the day, the one the offer uses
TRAIN = timedelta(hours=4, minutes=10)
ANCHOR_SLACK = 14  # days the anchor may lie behind the issue day

# what was known at a moment about the market days first..last
Source = Callable[[date, date, datetime], UnitData]


@dataclass(frozen=True)
class Result:
    """`hours` has one row per delivered hour: actual (NaN where unknown or a stand-in), the
    forecast, the same without bias correction, and the simple methods."""

    hours: pd.DataFrame
    day_types: dict[date, DayType]


def database_source(session: Session, unit: SettlementUnit) -> Source:
    return lambda first, last, moment: collect(session, unit, first, last, moment)


def _daily(load: pd.DataFrame) -> dict[date, float]:
    """Sums of the complete days without stand-ins."""
    good = load["mwh"].where(load["filled"] == 0)
    days = [market_day_period(stamp)[0] for stamp in pd.DatetimeIndex(load.index)]
    grouped = good.groupby(days)
    sums = grouped.sum()[grouped.count() == 24]
    return {day: float(value) for day, value in zip(sums.index, sums, strict=True)}


def _train(source: Source, begin: date, month: date, rounds: int, threads: int) -> Ensemble:
    """The model that the monthly job would have trained on the first of the month."""
    first = max(begin, month - HISTORY_DAYS * DAY)
    last = month - DAY
    known = source(first - features.HISTORY_DAYS * DAY, last, day_start(month) + TRAIN)
    rows = training_set(known, first, last)
    if not len(rows.load):
        raise ValueError(f"nothing to learn from before {month}")
    return Ensemble(ensemble.fit(rows.features, rows.load, rounds=rounds, threads=threads))


def run(
    source: Source,
    begin: date,
    first: date,
    last: date,
    now: datetime,
    *,
    horizon: int = 1,
    rounds: int = ensemble.ROUNDS,
    threads: int = 2,
) -> Result:
    """Forecast every delivery day first..last from `horizon` days before; `begin` is the first
    day of the history that models may learn from."""
    warm_up = first - (bias.DAYS + horizon + 2) * DAY  # the correction looks at earlier forecasts
    models: dict[date, Ensemble] = {}
    raw_days: dict[date, float] = {}
    parts: list[pd.DataFrame] = []
    for n in range((last - warm_up).days + 1):
        target = warm_up + n * DAY
        issue_day = target - horizon * DAY
        month = issue_day.replace(day=1)
        if month not in models:
            models[month] = _train(source, begin, month, rounds, threads)
        moment = day_start(issue_day) + ISSUE
        known = source(issue_day - (features.HISTORY_DAYS + ANCHOR_SLACK) * DAY, target, moment)
        anchor, hours = features.anchor_of(known.known_until)
        frame = features.build(known.inputs, [target], [anchor], hours)
        raw = models[month].predict(frame)
        raw_days[target] = float(raw.sum())
        if target < first:
            continue
        factor, _ = bias.factor(_daily(known.load), raw_days, anchor)
        parts.append(
            pd.DataFrame(
                {
                    "forecast": raw * factor,
                    "uncorrected": raw,
                    "last_day": frame["load_day_1"],
                    "last_week": frame["load_week_ago"],
                    "week_mean": frame["load_week_mean"],
                },
                index=frame.index,
            )
        )
    truth = source(first, last, now)
    hours_frame = pd.concat(parts)
    settled = truth.load["mwh"].where(truth.load["filled"] == 0)
    hours_frame.insert(0, "actual", settled.reindex(hours_frame.index))
    types = {first + n * DAY: t for n, t in enumerate(truth.inputs.day_types)}
    return Result(hours_frame, types)


METHODS = ("forecast", "uncorrected", "last_day", "last_week", "week_mean")


def _values(frame: pd.DataFrame, column: str) -> Array:
    return frame[column].to_numpy(dtype=np.float64)


def _measure(frame: pd.DataFrame, days: list[date], method: str) -> dict[str, float | int]:
    hourly = error(_values(frame, method), _values(frame, "actual"))
    both = frame[["actual", method]].dropna()
    kept = pd.Series(days, index=frame.index).reindex(both.index)
    grouped = both.groupby(kept.to_numpy())
    daily_sums = grouped.sum()[grouped["actual"].count() == 24]
    daily = error(_values(daily_sums, method), _values(daily_sums, "actual"))
    return {
        "mape": round(hourly.mape, 3),
        "daily_mape": round(daily.mape, 3),
        "bias": round(hourly.bias, 3),
        "hours": hourly.hours,
    }


def summarize(result: Result) -> dict[str, Any]:
    frame = result.hours
    placed = [market_day_period(stamp) for stamp in pd.DatetimeIndex(frame.index)]
    days = [day for day, _ in placed]
    hour = np.array([period - 1 for _, period in placed])
    kind = np.array([result.day_types[day].value for day in days])
    methods = {name: _measure(frame, days, name) for name in METHODS}

    def part(chosen: NDArray[np.bool_]) -> dict[str, float | int]:
        found = error(_values(frame, "forecast")[chosen], _values(frame, "actual")[chosen])
        return {"mape": round(found.mape, 3), "hours": found.hours}

    best, naive = methods["forecast"]["mape"], methods["last_day"]["mape"]
    return {
        "methods": methods,
        "improvement": round((1 - best / naive) * 100, 1),  # percent less error than last_day
        "by_hour": [part(hour == h) for h in range(24)],
        "by_day_type": {t.value: part(kind == t.value) for t in DayType if (kind == t.value).any()},
    }


def store(
    session: Session,
    unit: SettlementUnit,
    first: date,
    last: date,
    horizon: int,
    now: datetime,
    results: dict[str, Any],
) -> Backtest:
    row = Backtest(
        organization_id=unit.organization_id,
        settlement_unit_id=unit.id,
        created_at=now,
        first_day=first,
        last_day=last,
        horizon=horizon,
        features_version=features.VERSION,
        results=results,
    )
    session.add(row)
    session.commit()
    return row
