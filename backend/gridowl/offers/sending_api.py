# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Endpoints around the offer at the market."""

from dataclasses import asdict
from datetime import date, datetime

from fastapi import APIRouter, Request
from pydantic import BaseModel

from gridowl.connectors import service as connectors
from gridowl.connectors.base import MarketOffer, WriteMode
from gridowl.connectors.outbox import SendState
from gridowl.core import records
from gridowl.core.auth import CurrentUser, OperatorUser
from gridowl.core.db import SessionDep
from gridowl.core.models import User
from gridowl.core.time import utc_now
from gridowl.metering import service as metering
from gridowl.metering.models import Party, SettlementUnit
from gridowl.offers import results, sending
from gridowl.offers.models import OfferSending

router = APIRouter(prefix="/market-offer", tags=["market offer"])


class SendingOut(BaseModel):
    state: SendState
    started_at: datetime
    started_by: str | None
    checked_at: datetime | None
    transaction: str | None  # None: found at the market, not sent from here
    offer_ids: list[int]
    lots: list[int]
    market_version: int | None
    error: str | None
    message: str | None


class StatusOut(BaseModel):
    participant: str
    mode: WriteMode | None  # None: the participant has no connection
    last: SendingOut | None


class PartOut(BaseModel):
    offer_id: int
    unit: str
    version: int
    approved_by: str | None
    lots: int  # purchase positive, sale negative


class HeldOut(BaseModel):
    version: int
    changed_at: datetime | None
    lots: list[int | None]


class PreviewOut(BaseModel):
    participant: str
    parts: list[PartOut]
    lacking: list[str]
    lots: list[int]
    min_price: float | None
    max_price: float | None
    market_min_price: float
    market_max_price: float
    buy_limit: int | None
    sell_limit: int | None
    held: HeldOut | None
    problems: list[str]


class DayIn(BaseModel):
    settlement_unit_id: int  # any unit of the participant
    day: date


class SendIn(DayIn):
    offer_ids: list[int]
    market_version: int | None
    total_lots: int


def _party(session: SessionDep, unit_id: int, day: date, user: User) -> Party:
    """The participant that acts for the unit on the day: the offer is in its name."""
    unit = records.get_own(session, SettlementUnit, unit_id, user)
    return session.get_one(Party, metering.acting_party_id(session, unit, day))


def _sending(session: SessionDep, row: OfferSending | None) -> SendingOut | None:
    if row is None:
        return None
    by = session.get(User, row.started_by_id) if row.started_by_id else None
    return SendingOut(
        state=sending.state_of(row, utc_now()),
        started_at=row.started_at,
        started_by=by.name if by else None,
        checked_at=row.checked_at,
        transaction=row.transaction,
        offer_ids=row.offer_ids,
        lots=row.lots,
        market_version=row.market_version,
        error=row.error,
        message=row.message,
    )


def _held(held: MarketOffer | None) -> HeldOut | None:
    if held is None:
        return None
    return HeldOut(version=held.version, changed_at=held.changed_at, lots=sending.held_lots(held))


def _status(session: SessionDep, party: Party, day: date) -> StatusOut:
    account = connectors.market_account(session, party.id)
    return StatusOut(
        participant=party.name,
        mode=account.mode if account else None,
        last=_sending(session, sending.latest(session, party.id, day)),
    )


@router.get("")
def status(settlement_unit_id: int, day: date, user: CurrentUser, session: SessionDep) -> StatusOut:
    """What gridowl knows; the market is not asked."""
    return _status(session, _party(session, settlement_unit_id, day, user), day)


@router.get("/preview")
def preview(
    settlement_unit_id: int,
    day: date,
    user: OperatorUser,
    session: SessionDep,
    request: Request,
) -> PreviewOut:
    """What would be sent, next to what the market holds now."""
    party = _party(session, settlement_unit_id, day, user)
    found = sending.preview(session, party.id, day, request.app.state.settings)
    plan = found.plan
    parts: list[PartOut] = []
    for unit, offer in plan.offers:
        by = session.get(User, offer.approved_by_id) if offer.approved_by_id else None
        total = sum(hour.lots for hour in offer.hours)
        parts.append(
            PartOut(
                offer_id=offer.id,
                unit=unit.name,
                version=offer.version,
                approved_by=by.name if by else None,
                lots=total * sending.sign(unit),
            )
        )
    return PreviewOut(
        participant=party.name,
        parts=parts,
        lacking=[unit.name for unit in plan.lacking],
        lots=plan.lots,
        min_price=plan.prices[0] if plan.prices else None,
        max_price=plan.prices[1] if plan.prices else None,
        market_min_price=found.limits.minimum,
        market_max_price=found.limits.maximum,
        buy_limit=found.trading.buy if found.trading else None,
        sell_limit=found.trading.sell if found.trading else None,
        held=_held(found.held),
        problems=found.problems,
    )


@router.post("/send")
def send(data: SendIn, user: OperatorUser, session: SessionDep, request: Request) -> StatusOut:
    party = _party(session, data.settlement_unit_id, data.day, user)
    sending.send(
        session,
        party.id,
        data.day,
        data.offer_ids,
        data.market_version,
        data.total_lots,
        user,
        request.app.state.settings,
    )
    return _status(session, party, data.day)


@router.post("/check")
def check(data: DayIn, user: OperatorUser, session: SessionDep, request: Request) -> StatusOut:
    """Reads the market. POST, because the finding is written down."""
    party = _party(session, data.settlement_unit_id, data.day, user)
    sending.check(session, party.id, data.day, user, request.app.state.settings)
    return _status(session, party, data.day)


class ResultHourOut(BaseModel):
    hour: datetime
    offered_lots: int | None
    forecast_mwh: float | None
    lots: int | None
    price: float | None
    amount: float | None
    published_price: float | None
    price_differs: bool


class ResultOut(BaseModel):
    participant: str
    connected: bool
    hours: list[ResultHourOut]  # empty while nothing was fetched


@router.get("/result")
def result(settlement_unit_id: int, day: date, user: CurrentUser, session: SessionDep) -> ResultOut:
    """What the market matched for the participant, as the job fetched it."""
    party = _party(session, settlement_unit_id, day, user)
    return ResultOut(
        participant=party.name,
        connected=connectors.market_account(session, party.id) is not None,
        hours=[
            ResultHourOut(**asdict(row), price_differs=results.price_differs(row))
            for row in results.of_day(session, party.id, day)
        ],
    )
