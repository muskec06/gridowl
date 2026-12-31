# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Gateways, their keys and what their channels mean."""

import secrets
from datetime import datetime

from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from gridowl.core import audit, records
from gridowl.core.auth import token_hash
from gridowl.core.errors import Problem
from gridowl.core.models import User
from gridowl.field.models import Channel, Gateway, Quantity, RawValue
from gridowl.metering.models import Meter, Plant

KEY_START = "gwf_"  # so that a key found somewhere tells what it is


class GatewayIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    site_id: int


class ChannelIn(BaseModel):
    """Without a quantity the channel is only kept."""

    quantity: Quantity | None
    multiplier: float = Field(default=1.0, gt=0, le=1_000_000, allow_inf_nan=False)
    meter_id: int | None = None
    plant_id: int | None = None


def gateways(session: Session, user: User) -> list[Gateway]:
    query = (
        select(Gateway)
        .where(Gateway.organization_id == user.organization_id)
        .options(selectinload(Gateway.channels))
        .order_by(Gateway.name)
    )
    return list(session.scalars(query))


def new_key(session: Session, gateway: Gateway, user: User) -> str:
    """The old key ends at once. The new one is not stored and cannot be shown again."""
    key = KEY_START + secrets.token_urlsafe(32)
    gateway.key_hash = token_hash(key)
    audit.record(session, "new_key", Gateway.__tablename__, gateway.id, user=user)
    session.commit()
    return key


def withdraw_key(session: Session, gateway: Gateway, user: User) -> None:
    if gateway.key_hash is not None:
        gateway.key_hash = None
        audit.record(session, "withdraw_key", Gateway.__tablename__, gateway.id, user=user)
    session.commit()


def add(session: Session, data: GatewayIn, user: User) -> tuple[Gateway, str]:
    gateway = records.create(session, Gateway, data, user)
    return gateway, new_key(session, gateway, user)


def name_channel(session: Session, row_id: int, data: ChannelIn, user: User) -> Channel:
    channel = records.get_own(session, Channel, row_id, user)
    if data.meter_id is not None:
        records.get_own(session, Meter, data.meter_id, user)
    if data.plant_id is not None:
        records.get_own(session, Plant, data.plant_id, user)
    if data.quantity is None:
        data = ChannelIn(quantity=None)
    elif (data.meter_id is None) == (data.plant_id is None):
        raise Problem(
            "one_place", "a channel belongs to a meter or a plant", status=422, field="meter_id"
        )
    else:
        c = Channel
        place = c.meter_id == data.meter_id if data.meter_id else c.plant_id == data.plant_id
        taken = select(c.id).where(
            c.organization_id == user.organization_id,
            place,
            c.quantity == data.quantity,
            c.id != channel.id,
        )
        if session.scalar(taken.limit(1)) is not None:
            raise Problem(
                "channel_taken", "another channel already measures this", field="quantity"
            )
    return records.update(session, Channel, row_id, data, user)


def forget_raw(session: Session, organization_id: int, before: datetime) -> int:
    """Delete the raw values older than this; how many there were."""
    own = select(Channel.id).where(Channel.organization_id == organization_id)
    old = delete(RawValue).where(RawValue.channel_id.in_(own), RawValue.at < before)
    gone = len(session.scalars(old.returning(RawValue.channel_id)).all())
    session.commit()
    return gone
