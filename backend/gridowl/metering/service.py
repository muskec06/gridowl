# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Master data rules. Other modules use metering only through this file."""

from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from gridowl.core import records
from gridowl.core.errors import Problem
from gridowl.core.models import User
from gridowl.metering.models import (
    Direction,
    Meter,
    Plant,
    PortfolioMembership,
    SettlementUnit,
)
from gridowl.metering.schemas import MembershipIn, MeterIn, PlantIn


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
