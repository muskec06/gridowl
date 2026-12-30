# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""What the day-ahead market matched, held against the offer, the forecast and the price that the
Transparency platform publishes."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.connectors.base import MatchedHour, OfferGateway
from gridowl.connectors.models import ConnectorAccount
from gridowl.connectors.outbox import SendState
from gridowl.core.time import day_hours
from gridowl.forecast import service as forecast
from gridowl.market import service as market
from gridowl.metering.models import Direction
from gridowl.offers import sending
from gridowl.offers.lots import to_mwh
from gridowl.offers.models import OfferResult

PRICE_STEP = 0.005  # prices are published with two decimals


@dataclass(frozen=True)
class ResultHour:
    hour: datetime
    offered_lots: int | None  # what the market held, else what is approved here
    forecast_mwh: float | None  # of all consumption that the offer covers
    lots: int | None
    price: float | None
    amount: float | None  # TRY; to pay is positive, to receive negative
    published_price: float | None  # PTF of the Transparency platform, once it is final


def _current(session: Session, party_id: int, day: date) -> dict[datetime, OfferResult]:
    hours = day_hours(day)
    query = select(OfferResult).where(
        OfferResult.party_id == party_id,
        OfferResult.current,
        OfferResult.hour >= hours[0],
        OfferResult.hour <= hours[-1],
    )
    return {row.hour: row for row in session.scalars(query)}


def store(
    session: Session,
    account: ConnectorAccount,
    day: date,
    found: Sequence[MatchedHour],
    now: datetime,
) -> tuple[int, int]:
    """New and changed hours. The same result again changes nothing; another one becomes the
    current version and the old one stays."""
    if not found or account.party_id is None:
        return 0, 0
    hours, known = day_hours(day), _current(session, account.party_id, day)
    new = changed = 0
    for row in found:
        hour = hours[row.period - 1]
        old = known.get(hour)
        if old and (old.lots, old.price) == (row.lots, row.price):
            continue
        if old:
            old.current = False
            session.flush()  # before the new version takes its place in the index
            changed += 1
        else:
            new += 1
        session.add(
            OfferResult(
                organization_id=account.organization_id,
                party_id=account.party_id,
                hour=hour,
                version=old.version + 1 if old else 1,
                current=True,
                lots=row.lots,
                price=row.price,
                received_at=now,
            )
        )
    session.flush()
    return new, changed


def fetch(
    session: Session, gateway: OfferGateway, account: ConnectorAccount, day: date, now: datetime
) -> tuple[int, int]:
    return store(session, account, day, gateway.results(day), now)


def _forecast(session: Session, wanted: sending.Plan, day: date) -> list[float | None]:
    hours = day_hours(day)
    total: list[float | None] = [0.0] * len(hours)
    units = [u for u, _ in wanted.offers if u.direction is Direction.CONSUMPTION]
    if not units:
        return [None] * len(hours)
    for unit in units:
        run = forecast.latest(session, unit, day)
        said = {value.hour: value.mwh for value in run.values} if run else {}
        total = [
            None if so_far is None or hour not in said else so_far + said[hour]
            for hour, so_far in zip(hours, total, strict=True)
        ]
    return total


def of_day(session: Session, party_id: int, day: date) -> list[ResultHour]:
    """The hours of the day; empty while nothing was fetched."""
    known = _current(session, party_id, day)
    if not known:
        return []
    hours = day_hours(day)
    wanted = sending.plan(session, party_id, day)
    last = sending.latest(session, party_id, day)
    offered: list[int | None] = [None] * len(hours)
    if last and last.state is SendState.CONFIRMED:
        offered = [*last.lots]
    elif wanted.offers:
        offered = [*wanted.lots]
    said = _forecast(session, wanted, day)
    rows: list[ResultHour] = []
    for i, (hour, public) in enumerate(zip(hours, market.hours(session, hours), strict=True)):
        row = known.get(hour)
        rows.append(
            ResultHour(
                hour=hour,
                offered_lots=offered[i],
                forecast_mwh=said[i],
                lots=row.lots if row else None,
                price=row.price if row else None,
                amount=to_mwh(row.lots) * row.price if row else None,
                published_price=public.ptf if public.ptf_final else None,
            )
        )
    return rows


def price_differs(row: ResultHour) -> bool:
    if row.price is None or row.published_price is None:
        return False
    return abs(row.price - row.published_price) > PRICE_STEP
