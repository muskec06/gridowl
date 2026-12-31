# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""What a MWh of imbalance is worth: the regulation's rule.

Balancing and settlement regulation (DUY), article 110, in the wording that is in force since
2026-01-01 (Official Gazette 33122 of 2025-12-29). Sources: docs/integrations/epys.md.
"""

from datetime import date

from gridowl.connectors.base import SystemDirection
from gridowl.market.service import ParameterKind as Kind
from gridowl.market.service import Rules

_AT_LIMIT = 1.05
_KURUS = 0.005


def price(
    day: date, rules: Rules, *, surplus: bool, ptf: float, smf: float, direction: SystemDirection
) -> float | None:
    """TRY/MWh, by which the imbalance is multiplied: a shortage is negative energy, so a positive
    price costs there and earns on a surplus. None before the rule was in force."""
    kinds = (Kind.FLOOR, Kind.FEE, Kind.DAY_AHEAD_MAX, Kind.SAME_WAY, Kind.OTHER_WAY)
    numbers = [value for kind in kinds if (value := rules.on(kind, day)) is not None]
    if len(numbers) < len(kinds):
        return None
    floor, fee, limit, same_way, other_way = numbers
    if surplus:
        share = same_way if direction is SystemDirection.SURPLUS else other_way
        lower = min(ptf, smf)
        if lower < floor:
            return -fee * (1 + share)
        return lower * (1 - share)
    share = same_way if direction is SystemDirection.DEFICIT else other_way
    higher = max(ptf, smf)
    if abs(higher - limit) < _KURUS:
        return higher * _AT_LIMIT * (1 + share)
    return max(floor, higher) * (1 + share)
