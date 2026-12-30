# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Error measures of a forecast."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]


@dataclass(frozen=True)
class Error:
    mape: float  # mean of |forecast - actual| / actual, in percent
    bias: float  # sum of the errors in percent of the actual sum
    hours: int


def error(forecast: Array, actual: Array) -> Error:
    """Over the hours where both are known and something was consumed."""
    known = ~np.isnan(forecast) & ~np.isnan(actual) & (actual > 0)
    if not known.any():
        return Error(float("nan"), float("nan"), 0)
    f, a = forecast[known], actual[known]
    return Error(
        float(np.mean(np.abs(f - a) / a) * 100), float((f - a).sum() / a.sum() * 100), len(a)
    )
