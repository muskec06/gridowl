# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Collects the feature inputs of a settlement unit from the other modules."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

import pandas as pd
from sqlalchemy.orm import Session

from gridowl.connectors.base import WEATHER_VARIABLES
from gridowl.core.time import day_start, market_day_period
from gridowl.forecast.calendar import day_types
from gridowl.forecast.features import (
    HISTORY_DAYS,
    Inputs,
    anchor_of,
    build,
    make_inputs,
)
from gridowl.metering import service as metering
from gridowl.metering.models import SettlementUnit
from gridowl.weather import service as weather

DAY = timedelta(days=1)


@dataclass(frozen=True)
class UnitData:
    inputs: Inputs
    load: pd.DataFrame  # columns mwh and filled, see metering.portfolio
    known_until: datetime


def _weather(
    session: Session, site_ids: list[int], start: datetime, end: datetime, moment: datetime
) -> pd.DataFrame:
    """Mean of the unit's sites."""
    frames: list[pd.DataFrame] = []
    for site_id in site_ids:
        hours = weather.known_at(session, site_id, start, end, moment)
        if hours:
            index = pd.DatetimeIndex([hour.start for hour in hours])
            frames.append(pd.DataFrame([hour.values for hour in hours], index=index, dtype=float))
    if not frames:
        return pd.DataFrame(columns=list(WEATHER_VARIABLES), index=pd.DatetimeIndex([], tz="UTC"))
    return pd.concat(frames).groupby(level=0).mean()


def collect(
    session: Session, unit: SettlementUnit, first: date, last: date, moment: datetime
) -> UnitData:
    """What was known at the moment about the market days first..last."""
    start, end = day_start(first), day_start(last + DAY)
    readings = metering.portfolio(session, unit, start, end, moment)
    inputs = make_inputs(
        readings.hours["mwh"],
        readings.known_until,
        _weather(session, readings.site_ids, start, end, moment),
        day_types(session, unit.organization_id, first, last),
        first,
        last,
    )
    return UnitData(inputs, readings.hours, readings.known_until)


def issue_features(
    session: Session, unit: SettlementUnit, moment: datetime, targets: list[date]
) -> pd.DataFrame:
    """Features of the delivery days, issued at the moment."""
    # the anchor depends on the meters' arrival times, at most a week
    first = min(targets) - (HISTORY_DAYS + 14) * DAY
    data = collect(session, unit, first, max(targets), moment)
    anchor, hours = anchor_of(data.known_until)
    return build(data.inputs, targets, [anchor] * len(targets), hours)


def daily_sums(load: pd.DataFrame) -> dict[date, float]:
    """Sums of the complete days without stand-ins."""
    good = load["mwh"].where(load["filled"] == 0)
    days = [market_day_period(stamp)[0] for stamp in pd.DatetimeIndex(load.index)]
    grouped = good.groupby(days)
    sums = grouped.sum()[grouped.count() == 24]
    return {day: float(value) for day, value in zip(sums.index, sums, strict=True)}
