# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""A month of a participant: energy, trade, imbalance and result, beside what was settled."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import StrEnum

from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.core.time import day_hours, market_day_period, next_month
from gridowl.forecast import accuracy
from gridowl.metering import service as metering
from gridowl.metering.models import Direction, Party
from gridowl.offers import service as offers
from gridowl.offers.lots import to_mwh
from gridowl.settlement import comparison, deviation, imbalance
from gridowl.settlement.imbalance import Hour
from gridowl.settlement.models import SettledImbalance

DAY = timedelta(days=1)


class Reason(StrEnum):
    """Why a number may still change or is not whole."""

    RUNNING = "running"  # days of the month still to come
    NO_POSITION = "no_position"  # hours without a matching result or approved offers
    FROM_OFFERS = "from_offers"  # hours in which approved offers stand in
    NO_READING = "no_reading"
    NO_PRICE = "no_price"
    FILLED = "filled"
    PROVISIONAL_PRICE = "provisional_price"
    NOT_APPROVED = "not_approved"  # hours on own readings


@dataclass(frozen=True)
class UnitMonth:
    name: str
    direction: Direction
    hours: int  # with energy
    hours_expected: int  # so far
    metered_mwh: float | None
    offered_mwh: float | None  # approved offers
    offered_days: int
    forecast_mape: float | None
    forecast_bias: float | None


@dataclass(frozen=True)
class Totals:
    """Over the hours that have an amount. Money, TRY: to receive is positive."""

    hours: int
    bought_mwh: float
    sold_mwh: float
    trade_amount: float
    metered_mwh: float  # supply positive, withdrawal negative
    shortage_mwh: float
    surplus_mwh: float
    imbalance_amount: float

    @property
    def result(self) -> float:
        return self.trade_amount + self.imbalance_amount


@dataclass(frozen=True)
class Parts:
    """Settled less computed imbalance amount, TRY, by what made it."""

    trade: float  # another matched volume
    metered: float  # another energy at the meters
    other: float  # energy not known here, as bilateral or intraday
    price: float
    hours: float  # hours that only one of the two has


@dataclass(frozen=True)
class Settled:
    version: date
    published_at: datetime
    totals: Totals
    parts: Parts


@dataclass(frozen=True)
class Report:
    hours_expected: int  # so far
    units: list[UnitMonth]
    totals: Totals
    cost: float  # of the imbalance, against a perfect forecast
    reasons: dict[Reason, int]
    settled: Settled | None
    hours: list[Hour]
    deviation: deviation.Month | None  # the charge for leaving the schedule; not in the totals


def _computed(hours: Sequence[Hour]) -> Totals:
    known = [hour for hour in hours if hour.amount is not None]
    matched = [hour.matched_mwh or 0.0 for hour in known]
    volumes = [hour.imbalance_mwh or 0.0 for hour in known]
    return Totals(
        hours=len(known),
        bought_mwh=sum(mwh for mwh in matched if mwh > 0),
        sold_mwh=-sum(mwh for mwh in matched if mwh < 0),
        trade_amount=-sum((hour.matched_mwh or 0.0) * (hour.ptf or 0.0) for hour in known),
        metered_mwh=sum(hour.metered_mwh or 0.0 for hour in known),
        shortage_mwh=-sum(mwh for mwh in volumes if mwh < 0),
        surplus_mwh=sum(mwh for mwh in volumes if mwh > 0),
        imbalance_amount=sum(hour.amount or 0.0 for hour in known),
    )


def _settled_totals(rows: Sequence[SettledImbalance]) -> Totals:
    return Totals(
        hours=len(rows),
        bought_mwh=sum(row.matched_mwh for row in rows if row.matched_mwh > 0),
        sold_mwh=-sum(row.matched_mwh for row in rows if row.matched_mwh < 0),
        trade_amount=sum(row.matched_amount for row in rows),
        metered_mwh=sum(row.metered_mwh for row in rows),
        shortage_mwh=-sum(row.imbalance_mwh for row in rows if row.imbalance_mwh < 0),
        surplus_mwh=sum(row.imbalance_mwh for row in rows if row.imbalance_mwh > 0),
        imbalance_amount=sum(row.imbalance_amount for row in rows),
    )


def _parts(hours: Sequence[Hour], rows: Sequence[SettledImbalance]) -> Parts:
    """Each energy that differs is taken at the settled price; what is left is the price's."""
    own = {hour.hour: hour for hour in hours if hour.amount is not None}
    trade = metered = other = price = alone = 0.0
    for row in rows:
        hour = own.pop(row.hour, None)
        if hour is None:
            alone += row.imbalance_amount
            continue
        amount, volume = hour.amount or 0.0, hour.imbalance_mwh or 0.0
        worth = hour.price or 0.0
        if row.imbalance_mwh:
            worth = row.imbalance_amount / row.imbalance_mwh
        by_trade = row.matched_mwh - (hour.matched_mwh or 0.0)
        by_meter = row.metered_mwh - (hour.metered_mwh or 0.0)
        by_other = row.imbalance_mwh - volume - by_trade - by_meter
        trade += by_trade * worth
        metered += by_meter * worth
        other += by_other * worth
        price += volume * worth - amount
    alone -= sum(hour.amount or 0.0 for hour in own.values())
    return Parts(trade, metered, other, price, alone)


def _settled(session: Session, party: Party, period: date, hours: Sequence[Hour]) -> Settled | None:
    known = comparison.history(session, party.id, period)
    if not known:
        return None
    r = SettledImbalance
    query = select(r).where(r.settlement_id == known[0].id).order_by(r.hour)
    rows = session.scalars(query).all()
    if not rows:
        return None
    return Settled(
        known[0].version, known[0].published_at, _settled_totals(rows), _parts(hours, rows)
    )


def _units(
    session: Session, party: Party, first: date, last: date, now: datetime
) -> list[UnitMonth]:
    days = [first + n * DAY for n in range((last - first).days + 1)]
    found: list[UnitMonth] = []
    for unit in imbalance.traded_units(session, party.organization_id):
        mine = [day for day in days if metering.acting_party_id(session, unit, day) == party.id]
        if not mine:
            continue
        energy = imbalance.metered_of(session, party.id, unit, first, last)
        values = [energy[hour].mwh for day in mine for hour in day_hours(day) if hour in energy]
        offered = [offer for day in mine if (offer := offers.approved(session, unit, day))]
        said = None
        if unit.direction is Direction.CONSUMPTION:
            said = accuracy.accuracy_between(session, unit, mine[0], mine[-1], now)
        found.append(
            UnitMonth(
                name=unit.name,
                direction=unit.direction,
                hours=len(values),
                hours_expected=sum(len(day_hours(day)) for day in mine),
                metered_mwh=abs(sum(values)) if values else None,
                offered_mwh=sum(to_mwh(row.lots) for offer in offered for row in offer.hours)
                if offered
                else None,
                offered_days=len(offered),
                forecast_mape=said.mape if said else None,
                forecast_bias=said.bias if said else None,
            )
        )
    return found


def of_month(session: Session, party: Party, period: date, now: datetime) -> Report:
    """The month up to yesterday."""
    end = next_month(period) - DAY
    last = min(end, market_day_period(now)[0] - DAY)
    days = imbalance.of_days(session, party, period, last)
    hours = [hour for day in days for hour in day.hours]
    counts = {
        Reason.RUNNING: (end - max(last, period - DAY)).days,
        Reason.NO_POSITION: sum(hour.matched_mwh is None for hour in hours),
        Reason.FROM_OFFERS: sum(
            hour.matched_mwh is not None for day in days if day.from_offers for hour in day.hours
        ),
        Reason.NO_READING: sum(hour.metered_mwh is None for hour in hours),
        Reason.NO_PRICE: sum(
            hour.ptf is None or hour.smf is None or hour.direction is None for hour in hours
        ),
        Reason.FILLED: sum(hour.filled for hour in hours),
        Reason.PROVISIONAL_PRICE: sum(
            hour.ptf is not None and not hour.ptf_final for hour in hours
        ),
        Reason.NOT_APPROVED: sum(
            hour.metered_mwh is not None and not hour.approved for hour in hours
        ),
    }
    return Report(
        hours_expected=len(hours),
        units=_units(session, party, period, last, now) if last >= period else [],
        totals=_computed(hours),
        cost=sum(hour.cost or 0.0 for hour in hours),
        reasons={reason: count for reason, count in counts.items() if count > 0},
        settled=_settled(session, party, period, hours),
        hours=hours,
        deviation=deviation.of_month(session, party, period, last),
    )
