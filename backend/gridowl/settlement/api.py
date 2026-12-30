# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Approved meter data beside the own readings."""

from datetime import date, datetime

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gridowl.connectors.models import ConnectorKind
from gridowl.connectors.service import market_accounts
from gridowl.core import records
from gridowl.core.auth import CurrentUser
from gridowl.core.db import SessionDep
from gridowl.core.errors import not_found
from gridowl.core.models import User
from gridowl.metering.models import Direction, Meter, Party
from gridowl.settlement import comparison
from gridowl.settlement.models import Settlement

router = APIRouter(prefix="/settlement", tags=["settlement"])


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class MonthOut(BaseModel):
    party_id: int
    party: str
    period: date


class MonthsOut(BaseModel):
    connected: bool
    months: list[MonthOut]  # newest first


class VersionOut(_Out):
    version: date
    published_at: datetime
    received_at: datetime


class MeterMonthOut(_Out):
    code: str | None
    meter_id: int | None
    name: str | None
    kind: Direction
    state: comparison.State
    own_mwh: float | None
    approved_mwh: float | None
    settled_mwh: float | None
    previous_mwh: float | None
    hours_apart: int
    hours_not_approved: int
    hours_not_read: int
    hours_filled: int


class ComparisonOut(BaseModel):
    versions: list[VersionOut]  # the one that is shown first
    meters: list[MeterMonthOut]


class HourPairOut(_Out):
    hour: datetime
    own_mwh: float | None
    approved_mwh: float | None
    filled: bool
    apart: bool


@router.get("/months")
def months(user: CurrentUser, session: SessionDep) -> MonthsOut:
    """Months of which a settlement is here."""
    query = (
        select(Settlement.party_id, func.max(Party.name), Settlement.period)
        .join(Party, Party.id == Settlement.party_id)
        .where(Settlement.organization_id == user.organization_id)
        .group_by(Settlement.party_id, Settlement.period)
        .order_by(Settlement.period.desc(), Settlement.party_id)
    )
    found = [
        MonthOut(party_id=party_id, party=party, period=period)
        for party_id, party, period in session.execute(query)
    ]
    accounts = market_accounts(session, user.organization_id, ConnectorKind.EPYS)
    return MonthsOut(connected=bool(accounts), months=found)


def _history(session: Session, party_id: int, period: date, user: User) -> list[Settlement]:
    records.get_own(session, Party, party_id, user)
    found = comparison.history(session, party_id, period)
    if not found:
        raise not_found()
    return found


@router.get("/comparison")
def compare(party_id: int, period: date, user: CurrentUser, session: SessionDep) -> ComparisonOut:
    known = _history(session, party_id, period, user)
    rows = comparison.of_month(session, known[0], known[1] if len(known) > 1 else None)
    return ComparisonOut(
        versions=[VersionOut.model_validate(row) for row in known],
        meters=[MeterMonthOut.model_validate(row) for row in rows],
    )


@router.get("/comparison/{meter_id}")
def compare_hours(
    meter_id: int, party_id: int, period: date, user: CurrentUser, session: SessionDep
) -> list[HourPairOut]:
    meter = records.get_own(session, Meter, meter_id, user)
    known = _history(session, party_id, period, user)
    pairs = comparison.hours(session, known[0], meter)
    return [HourPairOut.model_validate(pair) for pair in pairs]
