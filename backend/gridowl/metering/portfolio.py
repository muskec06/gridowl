# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The hourly sum of a settlement unit's meters, now or as it was known at an earlier moment."""

from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gridowl.metering.gaps import due_until
from gridowl.metering.models import (
    STAND_INS,
    Direction,
    Meter,
    MeterReading,
    Quality,
    SettlementUnit,
)

_STAND_INS = [quality.value for quality in STAND_INS]
_REAL = [quality.value for quality in Quality if quality.is_real]


@dataclass(frozen=True)
class Portfolio:
    """`hours` has one row per hour (UTC start) with

    mwh: sum of the meters; NaN when one of them has no value
    filled: share of the meters whose value only stands in for a late reading
    """

    hours: pd.DataFrame
    known_until: datetime  # readings of later hours are not due yet and are left out
    site_ids: list[int]


def _meters(session: Session, unit: SettlementUnit) -> list[Meter]:
    return list(
        session.scalars(
            select(Meter)
            .where(Meter.settlement_unit_id == unit.id, Meter.active, Meter.kind == unit.direction)
            .order_by(Meter.id)
        )
    )


def _as_known(rows: pd.DataFrame, moment: datetime) -> pd.DataFrame:
    """One version per meter hour: the newest that was here at the moment. History that was
    imported later counts as if its first real reading had come on time."""
    here = rows[rows["received"] <= pd.Timestamp(moment)]
    here = here.drop_duplicates(["meter", "hour"], keep="last")
    later = rows[rows["quality"].isin(_REAL)].drop_duplicates(["meter", "hour"], keep="first")
    return pd.concat([here, later]).drop_duplicates(["meter", "hour"], keep="first")


def portfolio(
    session: Session, unit: SettlementUnit, start: datetime, end: datetime, moment: datetime
) -> Portfolio:
    """The unit's hours start <= hour < end as far as they were due and known at a moment."""
    meters = _meters(session, unit)
    until = min((due_until(meter, moment) for meter in meters), default=start)
    index = pd.date_range(start, max(start, min(end, until)), freq="h", inclusive="left")
    site_ids = sorted({meter.site_id for meter in meters if meter.site_id is not None})
    empty = pd.DataFrame({"mwh": np.nan, "filled": 0.0}, index=index)
    if not meters or index.empty:
        return Portfolio(empty, until, site_ids)

    r = MeterReading
    value = r.consumption_mwh if unit.direction is Direction.CONSUMPTION else r.generation_mwh
    ids = [meter.id for meter in meters]
    found = session.execute(
        select(r.meter_id, r.hour, r.received_at, value, r.quality)
        .where(r.meter_id.in_(ids), r.hour >= start, r.hour < index[-1] + timedelta(hours=1))
        .order_by(r.meter_id, r.hour, r.version)
    ).all()
    rows = pd.DataFrame(
        [
            (meter, hour, received, mwh, str(quality))
            for meter, hour, received, mwh, quality in found
        ],
        columns=["meter", "hour", "received", "mwh", "quality"],
    )
    if rows.empty:
        return Portfolio(empty, until, site_ids)
    known = _as_known(rows, moment)
    values = known.pivot(index="hour", columns="meter", values="mwh").reindex(index).astype(float)
    filled = (
        known.assign(filled=known["quality"].isin(_STAND_INS))
        .pivot(index="hour", columns="meter", values="filled")
        .reindex(index)
        .fillna(False)
        .astype(bool)
    )
    # a meter takes part from its first reading on
    begins = {
        row[0]: row[1]
        for row in session.execute(
            select(r.meter_id, func.min(r.hour))
            .where(r.meter_id.in_(ids), r.quality.in_(_REAL))
            .group_by(r.meter_id)
        )
    }
    begun = pd.DataFrame({m: index >= pd.Timestamp(begins[m]) for m in begins}, index=index)
    values = values.reindex(columns=begun.columns)
    lacking = (values.isna() & begun).any(axis=1) | ~begun.any(axis=1)
    hours = pd.DataFrame(
        {
            "mwh": values.sum(axis=1).mask(lacking),
            "filled": filled.sum(axis=1) / begun.sum(axis=1).clip(lower=1),
        },
        index=index,
    )
    return Portfolio(hours, until, site_ids)


def first_reading(session: Session, unit: SettlementUnit) -> datetime | None:
    """First hour with a reading of any of the unit's meters."""
    r = MeterReading
    ids = [meter.id for meter in _meters(session, unit)]
    query = select(func.min(r.hour)).where(r.meter_id.in_(ids), r.quality.in_(_REAL))
    return session.scalar(query)
