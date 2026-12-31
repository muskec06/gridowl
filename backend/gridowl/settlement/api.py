# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Approved meter data beside the own readings."""

from datetime import date, datetime, timedelta

from fastapi import APIRouter, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gridowl.connectors.base import SystemDirection
from gridowl.connectors.models import ConnectorKind
from gridowl.connectors.service import market_accounts
from gridowl.core import records
from gridowl.core.auth import CurrentUser
from gridowl.core.db import SessionDep
from gridowl.core.errors import not_found
from gridowl.core.export import XLSX
from gridowl.core.models import User
from gridowl.core.time import market_day_period, utc_now
from gridowl.metering.models import Direction, Meter, Party, SettlementUnit
from gridowl.settlement import (
    comparison,
    deviation,
    imbalance,
    payments,
    report,
    report_file,
    shadow,
)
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


class ParticipantOut(_Out):
    id: int
    name: str


class ImbalanceHourOut(_Out):
    hour: datetime
    matched_mwh: float | None
    metered_mwh: float | None
    approved: bool
    instructed_mwh: float
    imbalance_mwh: float | None
    ptf: float | None
    smf: float | None
    direction: SystemDirection | None
    price: float | None
    amount: float | None
    cost: float | None
    provisional: bool


class ImbalanceDayOut(BaseModel):
    """Sums over the hours that have an amount."""

    day: date
    from_offers: bool
    lacking: list[str]
    hours: int
    approved_hours: int
    provisional: bool
    metered_mwh: float  # taken or given, without a sign
    surplus_mwh: float
    shortage_mwh: float
    amount: float
    cost: float


@router.get("/imbalance/participants")
def imbalance_participants(
    day: date, user: CurrentUser, session: SessionDep
) -> list[ParticipantOut]:
    found = imbalance.participants(session, user.organization_id, day)
    return [ParticipantOut.model_validate(party) for party in found]


@router.get("/imbalance/month")
def imbalance_month(
    party_id: int, day: date, user: CurrentUser, session: SessionDep
) -> list[ImbalanceDayOut]:
    """The days of the month that holds the day, up to it."""
    party = records.get_own(session, Party, party_id, user)
    answer: list[ImbalanceDayOut] = []
    for row in imbalance.of_days(session, party, day.replace(day=1), day):
        known = [hour for hour in row.hours if hour.amount is not None]
        volumes = [hour.imbalance_mwh or 0.0 for hour in known]
        answer.append(
            ImbalanceDayOut(
                day=row.day,
                from_offers=row.from_offers,
                lacking=row.lacking,
                hours=len(known),
                approved_hours=sum(hour.approved for hour in known),
                provisional=any(hour.provisional for hour in known),
                metered_mwh=sum(abs(hour.metered_mwh or 0.0) for hour in known),
                surplus_mwh=sum(mwh for mwh in volumes if mwh > 0),
                shortage_mwh=-sum(mwh for mwh in volumes if mwh < 0),
                amount=sum(hour.amount or 0.0 for hour in known),
                cost=sum(hour.cost or 0.0 for hour in known),
            )
        )
    return answer


@router.get("/imbalance/day")
def imbalance_day(
    party_id: int, day: date, user: CurrentUser, session: SessionDep
) -> list[ImbalanceHourOut]:
    party = records.get_own(session, Party, party_id, user)
    return [
        ImbalanceHourOut.model_validate(hour)
        for row in imbalance.of_days(session, party, day, day)
        for hour in row.hours
    ]


class DeviationHourOut(_Out):
    hour: datetime
    planned_mwh: float
    instructed_mwh: float
    metered_mwh: float | None
    tolerated_mwh: float
    outside_mwh: float | None
    amount: float | None
    provisional: bool


class DeviationDayOut(BaseModel):
    """A unit's day. Sums over the hours with a schedule and energy; money to pay is negative."""

    unit_id: int
    unit: str
    direction: Direction
    day: date
    planned: bool
    at_tpys: bool
    hours: int
    outside_hours: int
    outside_mwh: float
    amount: float | None  # None while a price of an hour outside is missing
    outside: list[DeviationHourOut]


@router.get("/deviation/month")
def deviation_month(
    party_id: int, day: date, user: CurrentUser, session: SessionDep
) -> list[DeviationDayOut]:
    """Units that pay for leaving their schedule: the days of the month up to the day."""
    party = records.get_own(session, Party, party_id, user)
    answer: list[DeviationDayOut] = []
    for row in deviation.of_days(session, party, day.replace(day=1), day):
        amounts = [hour.amount for hour in row.outside if hour.amount is not None]
        answer.append(
            DeviationDayOut(
                unit_id=row.unit.id,
                unit=row.unit.name,
                direction=row.unit.direction,
                day=row.day,
                planned=row.planned,
                at_tpys=row.at_tpys,
                hours=len(row.known),
                outside_hours=len(row.outside),
                outside_mwh=sum(hour.outside_mwh or 0.0 for hour in row.outside),
                amount=sum(amounts) if len(amounts) == len(row.outside) else None,
                outside=[DeviationHourOut.model_validate(hour) for hour in row.outside],
            )
        )
    return answer


class UnitMonthOut(_Out):
    name: str
    direction: Direction
    hours: int
    hours_expected: int
    metered_mwh: float | None
    offered_mwh: float | None
    offered_days: int
    forecast_mape: float | None
    forecast_bias: float | None


class TotalsOut(_Out):
    hours: int
    bought_mwh: float
    sold_mwh: float
    trade_amount: float
    metered_mwh: float
    shortage_mwh: float
    surplus_mwh: float
    imbalance_amount: float
    result: float


class PartsOut(_Out):
    trade: float
    metered: float
    other: float
    price: float
    hours: float


class SettledOut(_Out):
    version: date
    published_at: datetime
    totals: TotalsOut
    parts: PartsOut


class DeviationMonthOut(_Out):
    hours: int
    hours_expected: int
    outside_hours: int
    outside_mwh: float
    amount: float | None
    invoiced: float | None


class ReportOut(_Out):
    hours_expected: int
    units: list[UnitMonthOut]
    totals: TotalsOut
    cost: float
    reasons: dict[report.Reason, int]
    settled: SettledOut | None
    deviation: DeviationMonthOut | None


@router.get("/report")
def month_report(party_id: int, period: date, user: CurrentUser, session: SessionDep) -> ReportOut:
    party = records.get_own(session, Party, party_id, user)
    found = report.of_month(session, party, period.replace(day=1), utc_now())
    return ReportOut.model_validate(found)


@router.get("/report/file")
def month_report_file(
    party_id: int, period: date, user: CurrentUser, session: SessionDep
) -> Response:
    party, month = records.get_own(session, Party, party_id, user), period.replace(day=1)
    found = report.of_month(session, party, month, utc_now())
    name, content = report_file.excel(found, party.name, month, user.locale)
    headers = {"Content-Disposition": f'attachment; filename="{name}"'}
    return Response(content, media_type=XLSX, headers=headers)


class SideOut(_Out):
    offered_mwh: float
    error_mwh: float
    cost: float | None


class ShadowHourOut(_Out):
    hour: datetime
    metered_mwh: float | None
    given_mwh: float | None
    ours_mwh: float | None
    given_cost: float | None
    ours_cost: float | None
    provisional: bool


class ShadowDayOut(BaseModel):
    """The offer really given and gridowl's, over the hours that have both and the energy."""

    day: date
    source: shadow.Source | None
    given: bool
    compared: int
    metered_mwh: float
    provisional: bool
    given_side: SideOut
    ours_side: SideOut
    saved: float | None  # TRY that gridowl's offer would have cost less
    hours: list[ShadowHourOut]


def _shadow(
    session: Session, unit_id: int, period: date, user: User
) -> tuple[SettlementUnit, list[shadow.Day]]:
    unit = records.get_own(session, SettlementUnit, unit_id, user)
    yesterday = market_day_period(utc_now())[0] - timedelta(days=1)
    return unit, shadow.of_month(session, unit, period.replace(day=1), yesterday)


@router.get("/shadow")
def shadow_month(
    settlement_unit_id: int, period: date, user: CurrentUser, session: SessionDep
) -> list[ShadowDayOut]:
    return [
        ShadowDayOut(
            day=row.day,
            source=row.source,
            given=row.given,
            compared=len(row.compared),
            metered_mwh=row.metered_mwh,
            provisional=any(hour.provisional for hour in row.compared),
            given_side=SideOut.model_validate(row.side(ours=False)),
            ours_side=SideOut.model_validate(row.side(ours=True)),
            saved=row.saved,
            hours=[ShadowHourOut.model_validate(hour) for hour in row.hours],
        )
        for row in _shadow(session, settlement_unit_id, period, user)[1]
    ]


@router.get("/shadow/file")
def shadow_file(
    settlement_unit_id: int, period: date, user: CurrentUser, session: SessionDep
) -> Response:
    unit, days = _shadow(session, settlement_unit_id, period, user)
    name, content = shadow.excel(days, unit.name, period, user.locale)
    headers = {"Content-Disposition": f'attachment; filename="{name}"'}
    return Response(content, media_type=XLSX, headers=headers)


class InvoiceItemOut(BaseModel):
    code: str
    name: str
    amount: float
    vat: float


class InvoiceOut(_Out):
    id: int
    party_id: int
    number: str
    period: date
    version: date
    issued_on: date
    due_on: date
    paid: bool
    total: float
    items: list[InvoiceItemOut]


class CollateralOut(_Out):
    party_id: int
    required: float
    posted: float
    missing: float
    complete_by: datetime | None
    since: datetime
    checked_at: datetime


class PaymentsOut(BaseModel):
    connected: bool
    parties: dict[int, str]
    invoices: list[InvoiceOut]
    collateral: list[CollateralOut]


@router.get("/payments")
def payments_of(user: CurrentUser, session: SessionDep) -> PaymentsOut:
    own = user.organization_id
    return PaymentsOut(
        connected=bool(market_accounts(session, own, ConnectorKind.EPYS)),
        parties={party.id: party.name for party in records.list_own(session, Party, user)},
        invoices=[InvoiceOut.model_validate(row) for row in payments.invoices(session, own)],
        collateral=[CollateralOut.model_validate(row) for row in payments.collateral(session, own)],
    )
