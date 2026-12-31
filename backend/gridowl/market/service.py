# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Storing and reading prices. Other modules use market only through this file."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import func, insert, select, update
from sqlalchemy.orm import Session

from gridowl.connectors.base import MarketData, MarketPrice, SystemDirection, SystemHour
from gridowl.core.time import day_hours, day_start
from gridowl.market.models import MarketValue, ParameterKind, Series
from gridowl.market.parameters import IN_FORCE, Rules, rules

__all__ = ["IN_FORCE", "ParameterKind", "Rules", "rules"]  # also for other modules

_CHUNK = 500
_SIGN = {SystemDirection.DEFICIT: -1.0, SystemDirection.BALANCED: 0.0, SystemDirection.SURPLUS: 1.0}


KURUS = 0.005  # below it two prices are the same


@dataclass(frozen=True)
class Stored:
    new: int = 0  # hours without a value until now
    changed: int = 0  # hours that got a newer version

    def __add__(self, other: "Stored") -> "Stored":
        return Stored(self.new + other.new, self.changed + other.changed)


def _current(
    session: Session, series: Series, start: datetime, last: datetime
) -> Sequence[MarketValue]:
    m = MarketValue
    query = (
        select(m)
        .where(m.series == series, m.current, m.hour >= start, m.hour <= last)
        .order_by(m.hour)
    )
    return session.scalars(query).all()


def store(session: Session, series: Series, values: Iterable[MarketPrice], now: datetime) -> Stored:
    """Write into the caller's transaction. The same value again changes nothing; another one, or
    its confirmation as final, becomes the current version and the old one stays. A provisional
    value never replaces a final one."""
    by_hour = {value.start: value for value in values}
    if not by_hour:
        return Stored()
    known = {row.hour: row for row in _current(session, series, min(by_hour), max(by_hour))}
    replaced: list[int] = []
    rows: list[dict[str, object]] = []
    for hour, value in sorted(by_hour.items()):
        old = known.get(hour)
        if old and (
            (old.value, old.final) == (value.value, value.final) or old.final > value.final
        ):
            continue
        if old:
            replaced.append(old.id)
        rows.append(
            {
                "series": series,
                "hour": hour,
                "version": old.version + 1 if old else 1,
                "current": True,
                "value": value.value,
                "final": value.final,
                "received_at": now,
            }
        )
    for i in range(0, len(replaced), _CHUNK):
        ids = replaced[i : i + _CHUNK]
        session.execute(
            update(MarketValue).where(MarketValue.id.in_(ids)).values(current=False),
            execution_options={"synchronize_session": False},
        )
    if rows:
        session.execute(insert(MarketValue), rows)
        session.expire_all()
    return Stored(len(rows) - len(replaced), len(replaced))


def fetch_day_ahead(
    session: Session, source: MarketData, first: date, last: date, now: datetime
) -> Stored:
    return store(session, Series.PTF, source.day_ahead_prices(first, last), now)


def fetch_balancing(
    session: Session, source: MarketData, first: date, last: date, now: datetime
) -> Stored:
    """SMF and the direction of the system."""
    prices = source.system_marginal_prices(first, last)
    directions = [
        MarketPrice(hour.start, _SIGN[hour.direction])
        for hour in source.system_directions(first, last)
    ]
    return store(session, Series.SMF, prices, now) + store(
        session, Series.DIRECTION, directions, now
    )


def store_operator(session: Session, found: Sequence[SystemHour], now: datetime) -> Stored:
    """SMF and direction as TPYS says them."""
    prices = [MarketPrice(hour.start, hour.price) for hour in found]
    directions = [MarketPrice(hour.start, _SIGN[hour.direction]) for hour in found]
    return store(session, Series.TPYS_SMF, prices, now) + store(
        session, Series.TPYS_DIRECTION, directions, now
    )


@dataclass(frozen=True)
class MarketHour:
    """What is known of an hour now; None: not published yet."""

    hour: datetime
    ptf: float | None = None
    ptf_final: bool = False
    smf: float | None = None
    direction: SystemDirection | None = None
    operator_smf: float | None = None  # as TPYS says it, where a connection reads it
    operator_differs: bool = False  # price or direction are not the published ones


def hours(session: Session, times: Sequence[datetime]) -> list[MarketHour]:
    """The newest values of the given hours, which are in order."""
    if not times:
        return []
    found = {
        series: {row.hour: row for row in _current(session, series, times[0], times[-1])}
        for series in Series
    }
    signs = {sign: direction for direction, sign in _SIGN.items()}
    answer: list[MarketHour] = []
    for hour in times:
        ptf, smf = found[Series.PTF].get(hour), found[Series.SMF].get(hour)
        way = found[Series.DIRECTION].get(hour)
        said, said_way = found[Series.TPYS_SMF].get(hour), found[Series.TPYS_DIRECTION].get(hour)
        differs = [
            abs(published.value - told.value) >= KURUS
            for published, told in ((smf, said), (way, said_way))
            if published and told
        ]
        answer.append(
            MarketHour(
                hour,
                ptf.value if ptf else None,
                ptf.final if ptf else False,
                smf.value if smf else None,
                signs[way.value] if way else None,
                said.value if said else None,
                any(differs),
            )
        )
    return answer


@dataclass(frozen=True)
class Mean:
    """Plain mean over the hours whose value is out."""

    value: float | None
    hours: int


def month_mean(session: Session, series: Series, day: date) -> Mean:
    """Of the calendar month that holds the day, as far as it is published."""
    first = day.replace(day=1)
    end = day_start((first + timedelta(days=32)).replace(day=1))
    m = MarketValue
    value, hours = session.execute(
        select(func.avg(m.value), func.count()).where(
            m.series == series, m.current, m.hour >= day_start(first), m.hour < end
        )
    ).one()
    return Mean(value, hours)


@dataclass(frozen=True)
class MarketDay:
    hours: list[MarketHour]
    ptf_month: Mean
    smf_month: Mean


def market_day(session: Session, day: date) -> MarketDay:
    return MarketDay(
        hours(session, day_hours(day)),
        month_mean(session, Series.PTF, day),
        month_mean(session, Series.SMF, day),
    )


def is_empty(session: Session, series: Series) -> bool:
    query = select(func.min(MarketValue.hour)).where(MarketValue.series == series)
    return session.scalar(query) is None


def newest(session: Session, series: Series) -> datetime | None:
    """The newest hour that has a value."""
    return session.scalar(select(func.max(MarketValue.hour)).where(MarketValue.series == series))
