# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""What a plant's energy of a day is worth at the day-ahead price.

An estimate: it knows nothing of offers, imbalance, support schemes or taxes.
"""

from dataclasses import dataclass
from datetime import date

from sqlalchemy.orm import Session

from gridowl.core.time import day_hours
from gridowl.market import service as market
from gridowl.metering import service as metering
from gridowl.metering.models import Plant
from gridowl.metering.readings import Step


@dataclass(frozen=True)
class Income:
    income: float | None  # TRY; None when no hour has both a reading and a price
    mwh: float | None  # energy of the hours that count
    mean_ptf: float | None  # of the day, to hold the plant's own mean price against
    hours: int  # hours that count
    stand_ins: bool  # some readings are filled or some prices are provisional


def income(session: Session, plant: Plant, day: date) -> Income:
    made = {
        row.bucket.start: row.bucket
        for row in metering.plant_generation(session, plant, day, day, Step.HOUR)
        if row.bucket.generation_mwh is not None
    }
    prices = market.hours(session, day_hours(day))
    known = [hour.ptf for hour in prices if hour.ptf is not None]
    counted = [
        (made[hour.hour], hour.ptf, hour.ptf_final)
        for hour in prices
        if hour.ptf is not None and hour.hour in made
    ]
    return Income(
        income=sum((b.generation_mwh or 0.0) * ptf for b, ptf, _ in counted) if counted else None,
        mwh=sum(b.generation_mwh or 0.0 for b, _, _ in counted) if counted else None,
        mean_ptf=sum(known) / len(known) if known else None,
        hours=len(counted),
        stand_ins=any(b.filled > 0 or not final for b, _, final in counted),
    )
