# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Forecast against what was measured, for the pages."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.core.time import day_hours, day_start, market_day_period
from gridowl.forecast.metrics import error
from gridowl.forecast.models import Backtest, ForecastRun, ForecastValue
from gridowl.metering import service as metering
from gridowl.metering.models import SettlementUnit
from gridowl.weather import service as weather

DAY = timedelta(days=1)


@dataclass(frozen=True)
class DayHour:
    hour: datetime
    actual_mwh: float | None
    provisional: bool  # one of the meters has a stand-in only
    temperature: float | None


def day_hours_of(session: Session, unit: SettlementUnit, day: date, now: datetime) -> list[DayHour]:
    """What was measured on a day so far, and its temperature: actual, or as forecast now."""
    start, end = day_start(day), day_start(day + DAY)
    known = metering.portfolio(session, unit, start, end, now)
    degrees: dict[datetime, list[float]] = {}
    for site_id in known.site_ids:
        for hour in weather.known_at(session, site_id, start, end, now):
            if (value := hour.values["temperature_2m"]) is not None:
                degrees.setdefault(hour.start, []).append(value)
    mwh = {
        stamp.to_pydatetime(): (float(value), float(filled) > 0)
        for stamp, value, filled in zip(
            pd.DatetimeIndex(known.hours.index),
            known.hours["mwh"],
            known.hours["filled"],
            strict=True,
        )
    }
    rows: list[DayHour] = []
    for hour in day_hours(day):
        value, filled = mwh.get(hour, (float("nan"), False))
        air = degrees.get(hour)
        rows.append(
            DayHour(
                hour,
                None if np.isnan(value) else value,
                filled,
                sum(air) / len(air) if air else None,
            )
        )
    return rows


@dataclass(frozen=True)
class DayError:
    day: date
    forecast_mwh: float
    actual_mwh: float | None  # None while hours are missing or stand-ins
    mape: float | None


@dataclass(frozen=True)
class Accuracy:
    mape: float | None
    bias: float | None
    days: list[DayError]
    by_hour: list[float | None]  # MAPE of the 24 hours of the day


def _number(value: float) -> float | None:
    return None if np.isnan(value) else value


def _last_before_delivery(
    session: Session, unit_id: int, first: date, last: date
) -> dict[date, int]:
    """Of each day the last forecast made before it began: the one an offer could use."""
    r = ForecastRun
    query = (
        select(r.day, r.id, r.issued_at)
        .where(r.settlement_unit_id == unit_id, r.day >= first, r.day <= last)
        .order_by(r.issued_at, r.id)
    )
    return {
        day: run_id
        for day, run_id, issued_at in session.execute(query)
        if issued_at < day_start(day)
    }


def accuracy(session: Session, unit: SettlementUnit, days: int, now: datetime) -> Accuracy:
    """Errors of the last days up to yesterday."""
    last = market_day_period(now)[0] - DAY
    return accuracy_between(session, unit, last - (days - 1) * DAY, last, now)


def accuracy_between(
    session: Session, unit: SettlementUnit, first: date, last: date, now: datetime
) -> Accuracy:
    """Hours with stand-ins do not count."""
    chosen = _last_before_delivery(session, unit.id, first, last)
    v = ForecastValue
    said = {
        hour: float(mwh)
        for hour, mwh in session.execute(
            select(v.hour, v.mwh).where(v.run_id.in_(chosen.values())).order_by(v.hour)
        )
    }
    if not said:
        return Accuracy(None, None, [], [None] * 24)
    known = metering.portfolio(session, unit, day_start(first), day_start(last + DAY), now).hours
    settled = known["mwh"].where(known["filled"] == 0)
    index = pd.DatetimeIndex(list(said))
    forecast = np.array(list(said.values()), dtype=np.float64)
    actual = settled.reindex(index).to_numpy(dtype=np.float64)
    placed = [market_day_period(hour) for hour in said]
    day_of = np.array([day.toordinal() for day, _ in placed])
    period = np.array([number for _, number in placed])

    rows: list[DayError] = []
    for day in sorted(chosen):
        mine = day_of == day.toordinal()
        total = float(actual[mine].sum())  # NaN when an hour is not settled
        found = error(forecast[mine], actual[mine])
        rows.append(DayError(day, float(forecast[mine].sum()), _number(total), _number(found.mape)))
    whole = error(forecast, actual)
    return Accuracy(
        _number(whole.mape),
        _number(whole.bias),
        rows,
        [_number(error(forecast[period == n], actual[period == n]).mape) for n in range(1, 25)],
    )


def backtests(session: Session, unit: SettlementUnit) -> Sequence[Backtest]:
    """Newest first."""
    b = Backtest
    return session.scalars(
        select(b).where(b.settlement_unit_id == unit.id).order_by(b.id.desc())
    ).all()
