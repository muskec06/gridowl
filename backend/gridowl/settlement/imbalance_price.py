# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""What a MWh of imbalance is worth: the regulation's rule and the numbers of the regulator.

Balancing and settlement regulation (DUY), article 110, in the wording that is in force since
2026-01-01 (Official Gazette 33122 of 2025-12-29). Sources: docs/integrations/epys.md.
"""

from dataclasses import dataclass
from datetime import date

from gridowl.connectors.base import SystemDirection


@dataclass(frozen=True)
class _Since:
    day: date  # first delivery day
    value: float


IN_FORCE = date(2026, 1, 1)
# k for a shortage, l for a surplus (board decision 14030)
_SAME_WAY, _OTHER_WAY = 0.06, 0.03
_FLOOR = [_Since(IN_FORCE, 150.0), _Since(date(2026, 11, 1), 100.0)]  # V, TRY/MWh (14911)
_FEE = [_Since(IN_FORCE, 100.0)]  # B, TRY/MWh: paid for a surplus when prices are below V
# highest price of the day-ahead market, TRY/MWh (14459, 15201)
_LIMIT = [
    _Since(IN_FORCE, 3400.0),
    _Since(date(2026, 4, 4), 4500.0),
    _Since(date(2027, 1, 1), 7500.0),
]
_AT_LIMIT = 1.05
_KURUS = 0.005


def _on(steps: list[_Since], day: date) -> float:
    return [step.value for step in steps if step.day <= day][-1]


def price(
    day: date, *, surplus: bool, ptf: float, smf: float, direction: SystemDirection
) -> float | None:
    """TRY/MWh, by which the imbalance is multiplied: a shortage is negative energy, so a positive
    price costs there and earns on a surplus. None before the rule was in force."""
    if day < IN_FORCE:
        return None
    if surplus:
        share = _SAME_WAY if direction is SystemDirection.SURPLUS else _OTHER_WAY
        lower = min(ptf, smf)
        if lower < _on(_FLOOR, day):
            return -_on(_FEE, day) * (1 + share)
        return lower * (1 - share)
    share = _SAME_WAY if direction is SystemDirection.DEFICIT else _OTHER_WAY
    higher = max(ptf, smf)
    if abs(higher - _on(_LIMIT, day)) < _KURUS:
        return higher * _AT_LIMIT * (1 + share)
    return max(_on(_FLOOR, day), higher) * (1 + share)
