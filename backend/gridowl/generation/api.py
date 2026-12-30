# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Outages and availability: everyone in the organization reads, operators write."""

from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Query, status

from gridowl.core import records
from gridowl.core.auth import CurrentUser, OperatorUser
from gridowl.core.db import SessionDep
from gridowl.core.errors import Problem
from gridowl.core.time import day_hours
from gridowl.generation import service
from gridowl.generation.models import Outage
from gridowl.generation.schemas import AvailableOut, OutageIn, OutageOut
from gridowl.metering.models import Plant

router = APIRouter(tags=["generation"])
MAX_DAYS = 62


@router.get("/outages")
def outages(user: CurrentUser, session: SessionDep) -> list[OutageOut]:
    return [OutageOut.model_validate(r) for r in records.list_own(session, Outage, user)]


@router.post("/outages", status_code=status.HTTP_201_CREATED)
def create_outage(data: OutageIn, user: OperatorUser, session: SessionDep) -> OutageOut:
    return OutageOut.model_validate(service.save_outage(session, data, user))


@router.put("/outages/{row_id}")
def update_outage(
    row_id: int, data: OutageIn, user: OperatorUser, session: SessionDep
) -> OutageOut:
    return OutageOut.model_validate(service.save_outage(session, data, user, row_id))


@router.get("/plants/{row_id}/availability")
def availability(
    row_id: int,
    first: Annotated[date, Query(alias="from")],
    last: Annotated[date, Query(alias="to")],
    user: CurrentUser,
    session: SessionDep,
) -> list[AvailableOut]:
    """MW the plant can give in every hour of the market days, both included."""
    if last < first:
        raise Problem("invalid_period", "ends before it starts", status=422, field="to")
    days = (last - first).days + 1
    if days > MAX_DAYS:
        raise Problem("range_too_long", "the range is too long", status=422, field="to")
    plant = records.get_own(session, Plant, row_id, user)
    hours = [hour for n in range(days) for hour in day_hours(first + timedelta(days=n))]
    values = service.available(session, plant, hours)
    return [AvailableOut(start=hour, mw=mw) for hour, mw in zip(hours, values, strict=True)]
