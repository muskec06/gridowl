# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Gives the approved offers of a day to the day-ahead market, when a person says so.

Nothing is sent twice: a row claims the day before the market is asked, and stays open while the
outcome is not known. Then only reading the market closes it."""

from collections.abc import Generator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from gridowl.connectors import service as connectors
from gridowl.connectors.base import (
    UNKNOWN_OUTCOME,
    ConnectorError,
    MarketOffer,
    OfferGateway,
    OfferPeriod,
    OfferPoint,
    PriceLimits,
    TradingLimit,
    WriteMode,
)
from gridowl.connectors.models import ConnectorAccount
from gridowl.core import audit, records
from gridowl.core.errors import Problem
from gridowl.core.models import User
from gridowl.core.time import utc_now
from gridowl.metering import service as metering
from gridowl.metering.models import Direction, Party, SettlementUnit
from gridowl.offers import service
from gridowl.offers.models import Offer, OfferSending, SendState
from gridowl.settings import Settings

PERIODS = range(1, 25)
OPEN = (SendState.SENDING, SendState.UNKNOWN)
LOOKING = timedelta(minutes=1)  # an answer older than this is too old to send on
RUNNING = timedelta(minutes=10)  # longer than the requests of one sending can take
ARRIVING = timedelta(minutes=1)  # until then an offer without an answer may still come in


@dataclass(frozen=True)
class Plan:
    """What the approved offers of a day come to."""

    offers: list[tuple[SettlementUnit, Offer]]
    lacking: list[SettlementUnit]  # units without an approved offer
    lots: list[int]  # purchase positive, sale negative
    prices: tuple[float, float] | None  # None if the offers do not agree on them


@dataclass(frozen=True)
class Preview:
    plan: Plan
    limits: PriceLimits
    trading: TradingLimit | None
    held: MarketOffer | None
    problems: list[str]


def sign(unit: SettlementUnit) -> int:
    """At the market a purchase is positive and a sale negative."""
    return 1 if unit.direction is Direction.CONSUMPTION else -1


def plan(session: Session, party_id: int, day: date) -> Plan:
    """The units for which the participant acts on the day, its own or in its portfolio."""
    party = session.get_one(Party, party_id)
    units = [
        unit
        for unit in session.scalars(
            select(SettlementUnit)
            .where(SettlementUnit.organization_id == party.organization_id)
            .order_by(SettlementUnit.id)
        )
        if metering.acting_party_id(session, unit, day) == party_id
    ]
    found = [(unit, service.approved(session, unit, day)) for unit in units]
    offers = [(unit, offer) for unit, offer in found if offer]
    lots = [0] * len(PERIODS)
    for unit, offer in offers:
        lots = [
            total + sign(unit) * hour.lots for total, hour in zip(lots, offer.hours, strict=True)
        ]
    prices = {(offer.min_price, offer.max_price) for _, offer in offers}
    low, high = prices.pop() if len(prices) == 1 else (None, None)
    return Plan(
        offers=offers,
        lacking=[unit for unit, offer in found if offer is None],
        lots=lots,
        prices=None if low is None or high is None else (low, high),
    )


def held_lots(held: MarketOffer) -> list[int | None]:
    """Quantity per period; None where it depends on the price."""
    found: dict[int, int | None] = {}
    for period in held.periods:
        quantities = {point.lots for point in period.points}
        found[period.period] = quantities.pop() if len(quantities) == 1 else None
    return [found.get(period, 0) for period in PERIODS]


def _same(
    held: MarketOffer | None, lots: Sequence[int], prices: tuple[float, float] | None
) -> bool:
    """Whether the market holds these numbers, hour by hour."""
    if held is None or prices is None or held_lots(held) != list(lots):
        return False
    return all((row.points[0].price, row.points[-1].price) == prices for row in held.periods)


def latest(session: Session, party_id: int, day: date) -> OfferSending | None:
    query = select(OfferSending).where(OfferSending.party_id == party_id, OfferSending.day == day)
    return session.scalars(query.order_by(OfferSending.id.desc())).first()


def state_of(row: OfferSending, now: datetime) -> SendState:
    """A sending that takes too long was cut off: its outcome is not known."""
    if row.state is SendState.SENDING and now >= row.started_at + RUNNING:
        return SendState.UNKNOWN
    return row.state


def at_market(row: OfferSending | None, offer: Offer) -> bool:
    return row is not None and row.state is SendState.CONFIRMED and offer.id in row.offer_ids


def _account(session: Session, party_id: int) -> ConnectorAccount:
    account = connectors.market_account(session, party_id)
    if account is None:
        raise Problem("no_market", "the participant has no connection to the day-ahead market")
    return account


@contextmanager
def _market(
    session: Session, account: ConnectorAccount, settings: Settings, mode: WriteMode
) -> Generator[OfferGateway]:
    try:
        with connectors.offer_gateway(account, settings, mode) as gateway:
            yield gateway
    finally:
        session.commit()  # keeps the health note, after an error too


def _look(gateway: OfferGateway, day: date, wanted: Plan) -> Preview:
    """Asks the market what stands in the way."""
    limits, held = gateway.price_limits(day), gateway.offer(day)
    trading = gateway.trading_limit(day)
    problems: list[str] = []
    if not gateway.is_open(day):
        problems.append("send_closed")
    if not wanted.offers:
        problems.append("send_nothing")
    elif wanted.prices != (limits.minimum, limits.maximum):
        problems.append("send_prices")
    elif _same(held, wanted.lots, wanted.prices):
        problems.append("send_same")
    if trading and (
        sum(max(n, 0) for n in wanted.lots) > trading.buy
        or sum(max(-n, 0) for n in wanted.lots) > trading.sell
    ):
        problems.append("send_limit")
    return Preview(wanted, limits, trading, held, problems)


def preview(session: Session, party_id: int, day: date, settings: Settings) -> Preview:
    """What would be sent and what the market holds now. Changes nothing."""
    row = latest(session, party_id, day)
    with _market(session, _account(session, party_id), settings, WriteMode.PREPARE) as gateway:
        found = _look(gateway, day, plan(session, party_id, day))
    if row and row.state in OPEN:
        found.problems.insert(0, "send_open")
    return found


def _finish(
    session: Session,
    row: OfferSending,
    state: SendState,
    user: User,
    error: str | None = None,
    message: str | None = None,
) -> None:
    before = records.snapshot(row)
    row.state, row.error = state, error
    row.message = message[:500] if message else None
    session.flush()
    after = records.snapshot(row)
    audit.record(session, "result", "offer_sending", row.id, user=user, before=before, after=after)
    session.commit()


def _compare(row: OfferSending, held: MarketOffer | None) -> bool:
    row.checked_at = utc_now()
    row.market_version = held.version if held else None
    return _same(held, row.lots, (row.min_price, row.max_price))


def _transmit(session: Session, gateway: OfferGateway, row: OfferSending, user: User) -> None:
    """The one request that binds, and the look at what became of it."""
    points = [
        (OfferPoint(row.min_price, lots), OfferPoint(row.max_price, lots)) for lots in row.lots
    ]
    periods = [OfferPeriod(n, pair) for n, pair in zip(PERIODS, points, strict=True)]
    code = message = None
    try:
        gateway.send_offer(row.day, periods, row.transaction or "")
    except ConnectorError as error:
        code, message = error.code, str(error)
        if code != UNKNOWN_OUTCOME:
            _finish(session, row, SendState.FAILED, user, code, message)
            return
    except Exception:
        _finish(session, row, SendState.UNKNOWN, user, UNKNOWN_OUTCOME)
        raise
    try:
        same = _compare(row, gateway.offer(row.day))
    except ConnectorError as error:
        _finish(session, row, SendState.UNKNOWN, user, error.code, message or str(error))
        return
    if same:
        _finish(session, row, SendState.CONFIRMED, user)
    elif code:  # without an answer it may still come in; a person looks again
        _finish(session, row, SendState.UNKNOWN, user, code, message)
    else:
        _finish(session, row, SendState.DIFFERENT, user)


def _row(
    account: ConnectorAccount, day: date, wanted: Plan, user: User, held_version: int | None
) -> OfferSending:
    low, high = wanted.prices or (0.0, 0.0)
    return OfferSending(
        organization_id=user.organization_id,
        party_id=account.party_id,
        connector_account_id=account.id,
        day=day,
        state=SendState.SENDING,
        started_at=utc_now(),
        started_by_id=user.id,
        offer_ids=[offer.id for _, offer in wanted.offers],
        lots=wanted.lots,
        min_price=low,
        max_price=high,
        version_before=held_version,
    )


def send(
    session: Session,
    party_id: int,
    day: date,
    seen_offers: Sequence[int],
    seen_version: int | None,
    typed_lots: int,
    user: User,
    settings: Settings,
) -> OfferSending:
    """Sends what the person saw and confirmed by typing its total; anything else is refused."""
    account = _account(session, party_id)
    if account.mode is not WriteMode.APPROVE:
        raise Problem("connector_prepare_only", "the connection only prepares files")
    wanted = plan(session, party_id, day)
    if not wanted.offers:
        raise Problem("send_nothing", "there is no approved offer")
    if wanted.prices is None:
        raise Problem("send_prices", "the offers do not agree on the prices")
    if sorted(seen_offers) != sorted(offer.id for _, offer in wanted.offers):
        raise Problem("send_changed", "another version was approved meanwhile")
    if typed_lots != sum(wanted.lots):
        raise Problem("send_total", "the total does not match", status=422, field="total_lots")
    row = _row(account, day, wanted, user, seen_version)
    row.transaction = str(uuid4())
    session.add(row)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise Problem("send_open", "an earlier sending is not closed") from None

    with _market(session, account, settings, WriteMode.APPROVE) as gateway:
        try:
            found = _look(gateway, day, wanted)
            if found.problems:
                raise Problem(found.problems[0], "the market would not take it")
            if (found.held.version if found.held else None) != seen_version:
                raise Problem("send_changed", "the offer at the market has changed meanwhile")
            if utc_now() > row.started_at + LOOKING:
                raise Problem("send_slow", "the market answers too slowly")
        except (Problem, ConnectorError):
            session.delete(row)  # nothing was sent
            session.commit()
            raise
        after = records.snapshot(row)
        audit.record(session, "send", "offer_sending", row.id, user=user, after=after)
        session.commit()
        _transmit(session, gateway, row, user)
    return row


def check(
    session: Session, party_id: int, day: date, user: User, settings: Settings
) -> OfferSending | None:
    """Reads the market and brings the last sending up to date. Offers that somebody entered on the
    market's own screen are found too."""
    account = _account(session, party_id)
    row, now = latest(session, party_id, day), utc_now()
    if row and state_of(row, now) is SendState.SENDING:
        raise Problem("send_running", "the offer is being sent just now")
    with _market(session, account, settings, WriteMode.PREPARE) as gateway:
        held = gateway.offer(day)
    wanted = plan(session, party_id, day)
    ids = [offer.id for _, offer in wanted.offers]
    uncovered = row is None or (row.state not in OPEN and row.offer_ids != ids)
    if uncovered and _same(held, wanted.lots, wanted.prices):
        row = _row(account, day, wanted, user, held.version if held else None)
        session.add(row)
        _compare(row, held)
        _finish(session, row, SendState.CONFIRMED, user)
        return row
    if row is None:
        return None
    if _compare(row, held):
        _finish(session, row, SendState.CONFIRMED, user)
    elif row.state is SendState.FAILED:
        session.commit()
    elif row.state in OPEN and row.market_version == row.version_before:
        if now < row.started_at + ARRIVING:
            _finish(session, row, SendState.UNKNOWN, user, UNKNOWN_OUTCOME, row.message)
        else:
            _finish(session, row, SendState.FAILED, user, "send_not_arrived")
    else:
        _finish(session, row, SendState.DIFFERENT, user)
    return row


def trouble(
    session: Session, organization_id: int, first: date, now: datetime
) -> list[OfferSending]:
    """Days from the first on whose last sending did not end well."""
    query = (
        select(OfferSending.party_id, OfferSending.day)
        .where(OfferSending.organization_id == organization_id, OfferSending.day >= first)
        .distinct()
    )
    rows = [latest(session, party_id, day) for party_id, day in session.execute(query)]
    good = (SendState.CONFIRMED, SendState.SENDING)
    return [row for row in rows if row and state_of(row, now) not in good]
