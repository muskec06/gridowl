# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The daily forecast: issue it, and find the newest one of a day."""

from collections.abc import Sequence
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from gridowl.connectors.base import WEATHER_VARIABLES
from gridowl.core import audit
from gridowl.core.errors import Problem
from gridowl.core.models import User
from gridowl.core.time import day_start, market_day_period
from gridowl.forecast import bias, features
from gridowl.forecast.data import collect, daily_sums
from gridowl.forecast.metrics import Array
from gridowl.forecast.models import ForecastModel, ForecastRun, ForecastValue, Method
from gridowl.forecast.training import active_model, load_ensemble
from gridowl.metering.models import Direction, SettlementUnit
from gridowl.settings import Settings

DAY = timedelta(days=1)
DAYS_AHEAD = 3  # tomorrow and two more, for weekends
WEEK = 7 * 24


def units(session: Session, organization_id: int) -> list[SettlementUnit]:
    """The settlement units whose consumption is forecast."""
    u = SettlementUnit
    query = select(u).where(
        u.organization_id == organization_id, u.direction == Direction.CONSUMPTION
    )
    return list(session.scalars(query.order_by(u.id)))


def delivery_days(moment: datetime) -> list[date]:
    """The days that a forecast issued at the moment is for."""
    today = market_day_period(moment)[0]
    return [today + n * DAY for n in range(1, DAYS_AHEAD + 1)]


def _said(session: Session, unit_id: int, before: date, moment: datetime) -> dict[date, float]:
    """Daily sums of the model for the days before `before`, without correction: of each day the
    last forecast made before it began."""
    r, v = ForecastRun, ForecastValue
    query = (
        select(r.day, r.issued_at, func.sum(v.uncorrected_mwh))
        .join(v, v.run_id == r.id)
        .where(
            r.settlement_unit_id == unit_id,
            r.method == Method.MODEL,
            r.day >= before - bias.DAYS * DAY,
            r.day < before,
            r.issued_at < moment,
        )
        .group_by(r.id, r.day, r.issued_at)
        .order_by(r.issued_at, r.id)
    )
    return {
        day: float(total)
        for day, issued_at, total in session.execute(query)
        if issued_at < day_start(day)
    }


def _predict(
    settings: Settings, model: ForecastModel | None, frame: pd.DataFrame
) -> tuple[Array | None, str | None]:
    """MWh of the model, or the reason why there are none."""
    if model is None:
        return None, "no_model"
    if frame[list(WEATHER_VARIABLES)].isna().any(axis=None):
        return None, "no_weather"
    try:
        return load_ensemble(settings, model).predict(frame), None
    except Problem as problem:
        return None, problem.code


def issue(
    session: Session,
    unit: SettlementUnit,
    moment: datetime,
    days: Sequence[date],
    settings: Settings,
    user: User | None = None,
) -> list[ForecastRun]:
    """Forecast the days with what is known at the moment. The caller commits."""
    first = min(days) - (features.HISTORY_DAYS + 14) * DAY
    data = collect(session, unit, first, max(days), moment)
    anchor, hours = features.anchor_of(data.known_until)
    if (max(days) - anchor).days > features.MAX_HORIZON:
        raise Problem("readings_too_old", f"readings are known until {data.known_until} only")
    frame = features.build(data.inputs, days, [anchor] * len(days), hours)
    week_mean = frame["load_week_mean"].to_numpy(dtype=np.float64)
    if np.isnan(week_mean).any():
        raise Problem("no_recent_readings", "an hour of the day has no reading in the last week")

    model = active_model(session, unit.id)
    predicted, reason = _predict(settings, model, frame)
    factor = 1.0
    if predicted is not None:
        said = _said(session, unit.id, anchor, moment)
        factor, _ = bias.factor(daily_sums(data.load), said, anchor)
    raw = week_mean if predicted is None else predicted
    known = data.load[data.load.index < pd.Timestamp(day_start(anchor))]
    runs: list[ForecastRun] = []
    for n, day in enumerate(days):
        rows = slice(n * 24, (n + 1) * 24)
        stamps = pd.DatetimeIndex(frame.index[rows])
        run = ForecastRun(
            organization_id=unit.organization_id,
            settlement_unit_id=unit.id,
            day=day,
            issued_at=moment,
            method=Method.WEEK_MEAN if predicted is None else Method.MODEL,
            reason=reason,
            model_id=model.id if model and predicted is not None else None,
            input_hash=features.digest(frame.iloc[rows]),
            known_until=data.known_until,
            filled_share=float(known["filled"].tail(WEEK).mean()),
            correction=factor,
            user_id=user.id if user else None,
            values=[
                ForecastValue(
                    hour=stamp.to_pydatetime(),
                    mwh=float(value) * factor,
                    uncorrected_mwh=float(value),
                )
                for stamp, value in zip(stamps, raw[rows], strict=True)
            ],
        )
        session.add(run)
        runs.append(run)
    session.flush()
    if user:
        for run in runs:
            audit.record(
                session,
                "issue",
                "forecast_run",
                run.id,
                user=user,
                after={"day": run.day.isoformat(), "method": run.method.value},
            )
    return runs


def runs_of(session: Session, unit: SettlementUnit, day: date) -> list[ForecastRun]:
    """Every forecast of a day, newest first."""
    r = ForecastRun
    return list(
        session.scalars(
            select(r)
            .where(r.settlement_unit_id == unit.id, r.day == day)
            .options(selectinload(r.values), selectinload(r.model))
            .order_by(r.issued_at.desc(), r.id.desc())
        )
    )


def latest(session: Session, unit: SettlementUnit, day: date) -> ForecastRun | None:
    """The newest forecast of a day: what an offer is made from."""
    return next(iter(runs_of(session, unit, day)), None)
