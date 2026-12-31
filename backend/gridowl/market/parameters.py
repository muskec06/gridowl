# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The regulator's numbers, each with the day from which it holds.

The numbers gridowl comes with stand here, so an update brings new ones to every installation; an
admin of the installation can add one in between (`market_parameter`). Sources:
docs/integrations/epys.md.
"""

from bisect import bisect_right
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.core import audit
from gridowl.core.errors import Problem, not_found
from gridowl.core.models import User
from gridowl.core.time import market_day_period, utc_now
from gridowl.market.models import MarketParameter
from gridowl.market.models import ParameterKind as Kind

IN_FORCE = date(2026, 1, 1)
NEW_CHARGE = date(2026, 11, 1)  # the invoice period after its publication on 2026-10-19
AMOUNTS = (
    Kind.DAY_AHEAD_MIN,
    Kind.DAY_AHEAD_MAX,
    Kind.BALANCING_MAX,
    Kind.FLOOR,
    Kind.FEE,
    Kind.DEVIATION_FLOOR,
)
SHARES = tuple(kind for kind in Kind if kind not in AMOUNTS)


@dataclass(frozen=True)
class Parameter:
    kind: Kind
    valid_from: date
    value: float
    source: str  # built in without a decision: `assumed` or `press`, worded by the page
    id: int | None = None  # None: came with gridowl


BUILT_IN = (
    Parameter(Kind.DAY_AHEAD_MIN, IN_FORCE, 0.0, "assumed"),
    Parameter(Kind.DAY_AHEAD_MAX, IN_FORCE, 3400.0, "press"),
    Parameter(Kind.DAY_AHEAD_MAX, date(2026, 4, 4), 4500.0, "EPDK 14459"),
    Parameter(Kind.DAY_AHEAD_MAX, date(2027, 1, 1), 7500.0, "EPDK 15201"),
    Parameter(Kind.BALANCING_MAX, IN_FORCE, 3400.0, "press"),
    Parameter(Kind.BALANCING_MAX, date(2026, 4, 4), 4500.0, "EPDK 14459"),
    Parameter(Kind.BALANCING_MAX, date(2027, 1, 1), 6000.0, "EPDK 15201"),
    Parameter(Kind.FLOOR, IN_FORCE, 150.0, "EPDK 14911"),
    Parameter(Kind.FLOOR, date(2026, 11, 1), 100.0, "EPDK 14911"),
    Parameter(Kind.FEE, IN_FORCE, 100.0, "DUY 110"),
    Parameter(Kind.SAME_WAY, IN_FORCE, 0.06, "EPDK 14030"),
    Parameter(Kind.OTHER_WAY, IN_FORCE, 0.03, "EPDK 14030"),
    Parameter(Kind.TOLERANCE_CONSUMPTION, date(2027, 1, 1), 0.30, "EPDK 14907"),
    Parameter(Kind.TOLERANCE_SOLAR, NEW_CHARGE, 0.08, "EPDK 14907"),
    Parameter(Kind.TOLERANCE_OTHER, NEW_CHARGE, 0.05, "EPDK 14907"),
    Parameter(Kind.TOLERANCE_UNLICENSED, NEW_CHARGE, 0.25, "EPDK 14907"),
    Parameter(Kind.DEVIATION_CONSUMPTION, date(2027, 1, 1), 0.01, "EPDK 14907"),
    Parameter(Kind.DEVIATION_LICENSED, NEW_CHARGE, 0.05, "EPDK 14907"),
    Parameter(Kind.DEVIATION_UNLICENSED, NEW_CHARGE, 0.01, "EPDK 14907"),
    Parameter(Kind.DEVIATION_FLOOR, NEW_CHARGE, 750.0, "DUY 110"),
)


class Rules:
    """What holds on which day. An added number goes before a built-in one of the same day."""

    def __init__(self, added: Iterable[Parameter] = ()) -> None:
        rows = {(row.kind, row.valid_from): row for row in (*BUILT_IN, *added)}
        self.rows = sorted(rows.values(), key=lambda row: row.valid_from)
        self._of = {kind: [row for row in self.rows if row.kind is kind] for kind in Kind}

    def on(self, kind: Kind, day: date) -> float | None:
        """None before the first day."""
        rows = self._of[kind]
        found = bisect_right([row.valid_from for row in rows], day)
        return rows[found - 1].value if found else None

    def price_limits(self, day: date) -> tuple[float, float] | None:
        """Lowest and highest price of the day-ahead market, TRY/MWh."""
        low, high = self.on(Kind.DAY_AHEAD_MIN, day), self.on(Kind.DAY_AHEAD_MAX, day)
        return None if low is None or high is None else (low, high)


def _plain(row: MarketParameter) -> Parameter:
    return Parameter(row.kind, row.valid_from, row.value, row.source, row.id)


def rules(session: Session) -> Rules:
    return Rules(_plain(row) for row in session.scalars(select(MarketParameter)))


def _snapshot(row: MarketParameter) -> dict[str, object]:
    return {
        "kind": row.kind.value,
        "valid_from": str(row.valid_from),
        "value": row.value,
        "source": row.source,
    }


def is_past(valid_from: date) -> bool:
    """Whether a number that holds from that day may already have been used."""
    return valid_from < market_day_period(utc_now())[0]


def add(
    session: Session, kind: Kind, valid_from: date, value: float, source: str, user: User
) -> None:
    if is_past(valid_from):
        raise Problem("parameter_past", "past days keep their numbers", field="valid_from")
    held = session.scalars(select(MarketParameter)).all()
    if any((row.kind, row.valid_from) == (kind, valid_from) for row in held):
        raise Problem("parameter_exists", "there is one from that day on", field="valid_from")
    row = MarketParameter(kind=kind, valid_from=valid_from, value=value, source=source)
    after = Rules(_plain(other) for other in (*held, row))
    for day in {other.valid_from for other in after.rows if other.valid_from >= valid_from}:
        limits = after.price_limits(day)
        if limits and limits[0] >= limits[1]:
            raise Problem("parameter_order", "the lowest price is above the highest", field="value")
    session.add(row)
    session.flush()
    audit.record(session, "create", "market_parameter", row.id, user=user, after=_snapshot(row))
    session.commit()


def remove(session: Session, row_id: int, user: User) -> None:
    """Takes back a number that somebody added, as long as no day has used it."""
    row = session.get(MarketParameter, row_id)
    if row is None:
        raise not_found()
    if is_past(row.valid_from):
        raise Problem("parameter_past", "past days keep their numbers")
    audit.record(session, "delete", "market_parameter", row.id, user=user, before=_snapshot(row))
    session.delete(row)
    session.commit()
