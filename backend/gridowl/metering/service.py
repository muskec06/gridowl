# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Master data rules. Other modules use metering only through this file."""

from datetime import date, datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from gridowl.connectors import service as connectors
from gridowl.connectors.models import ConnectorAccount, ConnectorKind
from gridowl.core import audit, records
from gridowl.core.errors import Problem
from gridowl.core.models import User
from gridowl.core.time import day_start
from gridowl.metering import gaps, readings
from gridowl.metering.models import (
    Direction,
    Meter,
    Plant,
    PortfolioMembership,
    Quality,
    SettlementUnit,
)
from gridowl.metering.plants import generation as plant_generation
from gridowl.metering.portfolio import Portfolio, first_reading, portfolio
from gridowl.metering.readings import HourValue, StoreResult
from gridowl.metering.schemas import MembershipIn, MeterIn, PlantIn
from gridowl.settings import Settings

__all__ = ["Portfolio", "first_reading", "plant_generation", "portfolio"]  # implemented elsewhere


def _check_unit(session: Session, unit_id: int | None, direction: Direction, user: User) -> None:
    if unit_id is None:
        return
    unit = session.get(SettlementUnit, unit_id)
    if unit and unit.organization_id == user.organization_id and unit.direction != direction:
        raise Problem(
            "direction_mismatch",
            "the settlement unit has the other direction",
            status=422,
            field="settlement_unit_id",
        )


def save_meter(session: Session, data: MeterIn, user: User, meter_id: int | None = None) -> Meter:
    _check_unit(session, data.settlement_unit_id, data.kind, user)
    account = session.get(ConnectorAccount, data.connector_account_id or 0)
    if (
        account
        and account.organization_id == user.organization_id
        and account.kind is not ConnectorKind.ARIL
    ):
        raise Problem(
            "connector_kind",
            "this connection has no meters",
            status=422,
            field="connector_account_id",
        )
    if meter_id is None:
        return records.create(session, Meter, data, user)
    return records.update(session, Meter, meter_id, data, user)


def save_plant(session: Session, data: PlantIn, user: User, plant_id: int | None = None) -> Plant:
    _check_unit(session, data.settlement_unit_id, Direction.GENERATION, user)
    if data.meter_id is not None:
        meter = session.get(Meter, data.meter_id)
        if meter and meter.kind is not Direction.GENERATION:
            raise Problem(
                "direction_mismatch", "not a generation meter", status=422, field="meter_id"
            )
    if plant_id is None:
        return records.create(session, Plant, data, user)
    return records.update(session, Plant, plant_id, data, user)


def save_membership(
    session: Session, data: MembershipIn, user: User, membership_id: int | None = None
) -> PortfolioMembership:
    """At most one participant acts for a unit on any day."""
    if data.valid_to and data.valid_to < data.valid_from:
        raise Problem("invalid_period", "ends before it starts", status=422, field="valid_to")
    other = PortfolioMembership
    overlap = select(other.id).where(
        other.organization_id == user.organization_id,
        other.settlement_unit_id == data.settlement_unit_id,
        or_(other.valid_to.is_(None), other.valid_to >= data.valid_from),
        other.valid_from <= (data.valid_to or date.max),
    )
    if membership_id is not None:
        overlap = overlap.where(other.id != membership_id)
    if session.scalar(overlap.limit(1)) is not None:
        raise Problem(
            "period_overlap", "another period covers these days", status=422, field="valid_from"
        )
    if membership_id is None:
        return records.create(session, other, data, user)
    return records.update(session, other, membership_id, data, user)


def acting_party_id(session: Session, unit: SettlementUnit, day: date) -> int:
    """The participant that offers and notifies for a unit on a day; the owner by default."""
    member = PortfolioMembership
    found = session.scalar(
        select(member.acting_party_id).where(
            member.settlement_unit_id == unit.id,
            member.valid_from <= day,
            or_(member.valid_to.is_(None), member.valid_to >= day),
        )
    )
    return found if found is not None else unit.party_id


def late_meters(session: Session, organization_id: int, now: datetime) -> int:
    """How many active meters have readings that should have arrived."""
    query = select(Meter).where(Meter.organization_id == organization_id, Meter.active)
    return sum(row.late for row in gaps.status(session, session.scalars(query).all(), now))


def sync_meter(
    session: Session,
    meter: Meter,
    first: date,
    last: date,
    settings: Settings,
    user: User | None = None,
) -> StoreResult:
    """Fetch the market days first..last from the meter's portal and store what has arrived."""
    account = session.get(ConnectorAccount, meter.connector_account_id or 0)
    if account is None or account.organization_id != meter.organization_id:
        raise Problem("no_connection", "the meter has no portal connection")
    start, end = day_start(first), day_start(last + timedelta(days=1))
    try:
        with connectors.meter_source(account, settings) as source:
            fetched = source.readings(meter.external_id, start, end)
        values = [
            HourValue(r.start, r.consumption_mwh, r.generation_mwh, Quality(r.quality))
            for r in fetched
        ]
        result = readings.store(session, meter, values, account.kind)
        if result.new or result.changed:
            audit.record(
                session,
                "sync",
                "meter",
                meter.id,
                user=user,
                organization_id=meter.organization_id,
                after={
                    "from": first.isoformat(),
                    "to": last.isoformat(),
                    "new": result.new,
                    "changed": result.changed,
                },
            )
        return result
    finally:
        session.commit()  # keeps the account's health note, after an error too
