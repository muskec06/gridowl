# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Endpoints around the KGÜP and the EAK at TPYS."""

from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field

from gridowl.connectors import service as connectors
from gridowl.connectors.base import Regulation, Shortfall, WriteMode
from gridowl.connectors.models import ConnectorKind
from gridowl.connectors.outbox import SendState, state_of
from gridowl.core import records
from gridowl.core.auth import CurrentUser, OperatorUser
from gridowl.core.db import SessionDep
from gridowl.core.models import User
from gridowl.core.time import utc_now
from gridowl.generation import service as generation
from gridowl.metering import service as metering
from gridowl.metering.models import Party, SettlementUnit
from gridowl.schedules import instructions, service
from gridowl.schedules.models import NoticeKind, ScheduleSending

router = APIRouter(prefix="/system-notice", tags=["system notice"])


class SendingOut(BaseModel):
    state: SendState
    started_at: datetime
    started_by: str | None
    checked_at: datetime | None
    found: bool  # it was at TPYS already, not sent from here
    megawatts: list[float]
    explanation: str | None
    error: str | None
    message: str | None


class NoticeOut(BaseModel):
    kind: NoticeKind
    current: bool  # TPYS was seen to hold what is approved now
    last: SendingOut | None


class StatusOut(BaseModel):
    participant: str
    mode: WriteMode | None  # None: the participant has no connection
    notices: list[NoticeOut]  # empty: nothing is notified for the unit


class PreviewOut(BaseModel):
    participant: str
    unit: str
    megawatts: list[float]
    held: list[float] | None
    limit: list[float] | None  # the EAK at TPYS, for a KGÜP
    lacking: list[float]  # MW per hour below the installed power, for an EAK
    needs_reason: bool
    justified: bool  # an explanation is needed
    fixed: int  # first hours that have begun and keep what TPYS holds
    below: list[int]  # periods with an EAK lower than the KGÜP at TPYS
    problems: list[str]
    seen: str


class NoticeIn(BaseModel):
    settlement_unit_id: int
    day: date
    kind: NoticeKind


class SendIn(NoticeIn):
    seen: str
    total_mwh: Decimal
    reason: Shortfall | None = None
    explanation: Annotated[str, Field(max_length=250)] | None = None


def _sending(session: SessionDep, row: ScheduleSending | None) -> SendingOut | None:
    if row is None:
        return None
    by = session.get(User, row.started_by_id) if row.started_by_id else None
    return SendingOut(
        state=state_of(row, utc_now()),
        started_at=row.started_at,
        started_by=by.name if by else None,
        checked_at=row.checked_at,
        found=row.found,
        megawatts=row.megawatts,
        explanation=row.explanation,
        error=row.error,
        message=row.message,
    )


def _status(session: SessionDep, unit: SettlementUnit, day: date) -> StatusOut:
    party = session.get_one(Party, metering.acting_party_id(session, unit, day))
    account = connectors.market_account(session, party.id, ConnectorKind.TPYS)
    return StatusOut(
        participant=party.name,
        mode=account.mode if account else None,
        notices=[
            NoticeOut(
                kind=kind,
                current=service.at_tpys(session, unit, day, kind) is not None,
                last=_sending(session, service.latest(session, unit, day, kind)),
            )
            for kind in service.kinds(session, unit)
        ],
    )


@router.get("")
def status(settlement_unit_id: int, day: date, user: CurrentUser, session: SessionDep) -> StatusOut:
    """What gridowl knows; TPYS is not asked."""
    return _status(session, records.get_own(session, SettlementUnit, settlement_unit_id, user), day)


def _floats(values: Sequence[Decimal] | None) -> list[float] | None:
    return None if values is None else [float(value) for value in values]


@router.get("/preview")
def preview(
    settlement_unit_id: int,
    day: date,
    kind: NoticeKind,
    user: OperatorUser,
    session: SessionDep,
    request: Request,
) -> PreviewOut:
    """What would be sent, next to what TPYS holds now."""
    unit = records.get_own(session, SettlementUnit, settlement_unit_id, user)
    found = service.preview(session, unit, day, kind, request.app.state.settings)
    party = session.get_one(Party, metering.acting_party_id(session, unit, day))
    return PreviewOut(
        participant=party.name,
        unit=unit.name,
        megawatts=[float(mw) for mw in found.wanted.megawatts],
        held=_floats(found.held),
        limit=_floats(found.limit),
        lacking=[float(sum(hour.lacking.values())) for hour in found.wanted.hours],
        needs_reason=found.wanted.needs_reason,
        justified=found.justified,
        fixed=found.fixed,
        below=found.below,
        problems=found.problems,
        seen=found.seen,
    )


@router.post("/send")
def send(data: SendIn, user: OperatorUser, session: SessionDep, request: Request) -> StatusOut:
    unit = records.get_own(session, SettlementUnit, data.settlement_unit_id, user)
    service.send(
        session,
        unit,
        data.day,
        data.kind,
        data.seen,
        data.total_mwh,
        data.reason,
        (data.explanation or "").strip() or None,
        user,
        request.app.state.settings,
    )
    return _status(session, unit, data.day)


@router.post("/check")
def check(data: NoticeIn, user: OperatorUser, session: SessionDep, request: Request) -> StatusOut:
    """Reads TPYS. POST, because the finding is written down."""
    unit = records.get_own(session, SettlementUnit, data.settlement_unit_id, user)
    service.check(session, unit, data.day, data.kind, user, request.app.state.settings)
    return _status(session, unit, data.day)


class InstructionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    number: str
    regulation: Regulation
    start_at: datetime
    end_at: datetime
    megawatts: float


class InstructionsOut(BaseModel):
    connected: bool
    items: list[InstructionOut]
    change: list[float]  # MW per hour, less is negative
    plants: int  # that share the unit's schedule


@router.get("/instructions")
def instructions_of(
    settlement_unit_id: int, day: date, user: CurrentUser, session: SessionDep
) -> InstructionsOut:
    """Instructions to the unit, as the job fetched them."""
    unit = records.get_own(session, SettlementUnit, settlement_unit_id, user)
    party_id = metering.acting_party_id(session, unit, day)
    rows = instructions.of_day(session, unit, day)
    return InstructionsOut(
        connected=connectors.market_account(session, party_id, ConnectorKind.TPYS) is not None,
        items=[InstructionOut.model_validate(row) for row in rows],
        change=instructions.mean_change(rows, day),
        plants=len(generation.notifying(session, unit.id)),
    )
