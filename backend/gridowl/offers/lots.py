# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The only place where energy becomes lots and back."""

from decimal import ROUND_HALF_UP, Decimal

LOTS_PER_MWH = 10


def to_lots(mwh: float) -> int:
    """Nearest whole lot; exactly half a lot goes up. The float's noise is cut off first, so that
    0.35 MWh is 4 lots although the stored number is a little less."""
    exact = Decimal(repr(round(mwh, 9))) * LOTS_PER_MWH
    return int(exact.to_integral_value(ROUND_HALF_UP))


def to_mwh(lots: int) -> float:
    return lots / LOTS_PER_MWH
