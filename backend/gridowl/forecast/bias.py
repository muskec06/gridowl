# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Correction of a level error that the last settled days show."""

from collections.abc import Mapping, Sequence
from datetime import date, timedelta

import numpy as np

DAYS = 7
STRENGTH = 0.5  # half of the seen error: the rest may be chance
MIN_DAYS = 3
LIMITS = (0.8, 1.25)  # a broken week must not double tomorrow


def factor(
    actual: Mapping[date, float], forecast: Mapping[date, float], before: date
) -> tuple[float, Sequence[date]]:
    """Multiplier for the days from `before` on, and the days it was taken from.

    Both hold daily sums in MWh; `actual` has only complete days without stand-ins, `forecast`
    is what the model said without a correction.
    """
    days = [before - timedelta(days=n) for n in range(1, DAYS + 1)]
    used = [d for d in days if d in actual and forecast.get(d, 0) > 0]
    if len(used) < MIN_DAYS:
        return 1.0, []
    ratio = float(np.mean([actual[d] / forecast[d] for d in used]))
    return float(np.clip(1 + STRENGTH * (ratio - 1), *LIMITS)), used
