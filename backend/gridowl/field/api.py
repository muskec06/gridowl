# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Intake for gateways, and their administration."""

from datetime import date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, ValidationError

from gridowl.core import records
from gridowl.core.auth import AdminUser, CurrentUser, OperatorUser
from gridowl.core.db import SessionDep
from gridowl.core.errors import Problem
from gridowl.core.time import market_day_period, utc_now
from gridowl.field import energy, intake, service
from gridowl.field.counters import EventKind
from gridowl.field.models import CounterEvent, Gateway, Quantity

# for devices, which have a key and no user
device_router = APIRouter(prefix="/field/v1", tags=["field"])
router = APIRouter(tags=["field"])

_bearer = HTTPBearer(auto_error=False)


def _gateway(
    session: SessionDep,
    request: Request,
    given: Annotated[HTTPAuthorizationCredentials | None, Security(_bearer)],
) -> Gateway:
    found = intake.gateway_of(session, given.credentials) if given else None
    if found is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "unknown key", {"WWW-Authenticate": "Bearer"}
        )
    if not request.app.state.field_throttle.allows(found.id):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "too many batches", {"Retry-After": "60"}
        )
    return found


async def _body(request: Request, _gateway: Annotated[Gateway, Depends(_gateway)]) -> bytes:
    """Read only after the key was checked, and never more than the limit."""
    content = bytearray()
    async for part in request.stream():
        content += part
        if len(content) > intake.MAX_BYTES:
            raise Problem("batch_too_large", f"more than {intake.MAX_BYTES} bytes", status=413)
    return bytes(content)


@device_router.post("/readings")
def take(
    gateway: Annotated[Gateway, Depends(_gateway)],
    content: Annotated[bytes, Depends(_body)],
    session: SessionDep,
    request: Request,
) -> intake.Answer:
    try:
        batch = intake.Batch.model_validate_json(content)
    except ValidationError as error:
        first = error.errors(include_url=False, include_input=False)[0]
        where = ".".join(str(part) for part in first["loc"])
        raise Problem("bad_batch", f"{where}: {first['msg']}"[:300], status=422) from None
    keep = timedelta(days=request.app.state.settings.field_raw_days)
    answer = intake.take(session, gateway, batch, utc_now(), keep)
    session.commit()
    return answer


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class EarlierMultiplier(BaseModel):
    until: date  # first day without it
    value: float


class EventOut(_Out):
    at: datetime
    kind: EventKind
    before: float
    after: float


class ChannelOut(_Out):
    id: int
    tag: str
    quantity: Quantity | None
    multiplier: float
    earlier_multipliers: list[EarlierMultiplier]
    meter_id: int | None
    plant_id: int | None
    last_at: datetime | None
    last_value: float | None
    last_event: EventOut | None = None


class GatewayOut(_Out):
    id: int
    name: str
    site_id: int
    has_key: bool
    last_seen_at: datetime | None
    clock_off_seconds: float | None
    clock_wrong: bool
    channels: list[ChannelOut]


class KeyOut(BaseModel):
    id: int
    key: str  # shown this once


def _out(row: Gateway, events: dict[int, CounterEvent]) -> GatewayOut:
    channels = [ChannelOut.model_validate(channel) for channel in row.channels]
    for channel in channels:
        if event := events.get(channel.id):
            channel.last_event = EventOut.model_validate(event)
    return GatewayOut(
        id=row.id,
        name=row.name,
        site_id=row.site_id,
        has_key=row.key_hash is not None,
        last_seen_at=row.last_seen_at,
        clock_off_seconds=row.clock_off_seconds,
        clock_wrong=abs(row.clock_off_seconds or 0) > intake.CLOCK_LIMIT.total_seconds(),
        channels=channels,
    )


@router.get("/gateways")
def list_gateways(user: CurrentUser, session: SessionDep) -> list[GatewayOut]:
    events = service.last_events(session, user)
    return [_out(row, events) for row in service.gateways(session, user)]


class DayPairOut(_Out):
    meter_id: int
    day: date
    hours: int
    field_mwh: float
    osos_mwh: float
    percent: float | None
    apart: bool


@router.get("/gateways/comparison")
def comparison(user: CurrentUser, session: SessionDep) -> list[DayPairOut]:
    """What the gateways counted beside OSOS, for the last week."""
    today = market_day_period(utc_now())[0]
    meters = energy.measured(session, user.organization_id)
    pairs = energy.compare(session, meters, today - timedelta(days=7), today)
    return [DayPairOut.model_validate(pair) for pair in pairs]


@router.post("/gateways", status_code=status.HTTP_201_CREATED)
def add_gateway(data: service.GatewayIn, user: AdminUser, session: SessionDep) -> KeyOut:
    gateway, key = service.add(session, data, user)
    return KeyOut(id=gateway.id, key=key)


@router.put("/gateways/{row_id}")
def change_gateway(
    row_id: int, data: service.GatewayIn, user: AdminUser, session: SessionDep
) -> GatewayOut:
    row = records.update(session, Gateway, row_id, data, user)
    return _out(row, service.last_events(session, user))


@router.post("/gateways/{row_id}/key")
def new_key(row_id: int, user: AdminUser, session: SessionDep) -> KeyOut:
    gateway = records.get_own(session, Gateway, row_id, user)
    return KeyOut(id=gateway.id, key=service.new_key(session, gateway, user))


@router.delete("/gateways/{row_id}/key", status_code=status.HTTP_204_NO_CONTENT)
def withdraw_key(row_id: int, user: AdminUser, session: SessionDep) -> None:
    service.withdraw_key(session, records.get_own(session, Gateway, row_id, user), user)


@router.put("/gateway-channels/{row_id}")
def name_channel(
    row_id: int, data: service.ChannelIn, user: OperatorUser, session: SessionDep
) -> ChannelOut:
    return ChannelOut.model_validate(service.name_channel(session, row_id, data, user))
