# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Outages and availability: everyone in the organization reads, operators write."""

from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from gridowl.core import records
from gridowl.core.auth import CurrentUser, OperatorUser
from gridowl.core.db import SessionDep
from gridowl.core.errors import Problem
from gridowl.core.models import User
from gridowl.core.time import day_hours, utc_now
from gridowl.generation import outages as outage_records
from gridowl.generation import plans as plan_versions
from gridowl.generation.income import income as day_income
from gridowl.generation.models import Outage, Plan, PlanState
from gridowl.generation.schemas import (
    AvailableOut,
    ExportOut,
    IncomeOut,
    IssueOut,
    OutageIn,
    OutageOut,
    PlanChange,
    PlanHourOut,
    PlanIn,
    PlanOut,
)
from gridowl.metering.models import Plant

router = APIRouter(tags=["generation"])
MAX_DAYS = 62


@router.get("/outages")
def outages(user: CurrentUser, session: SessionDep) -> list[OutageOut]:
    return [OutageOut.model_validate(r) for r in records.list_own(session, Outage, user)]


@router.post("/outages", status_code=status.HTTP_201_CREATED)
def create_outage(data: OutageIn, user: OperatorUser, session: SessionDep) -> OutageOut:
    return OutageOut.model_validate(outage_records.save_outage(session, data, user))


@router.put("/outages/{row_id}")
def update_outage(
    row_id: int, data: OutageIn, user: OperatorUser, session: SessionDep
) -> OutageOut:
    return OutageOut.model_validate(outage_records.save_outage(session, data, user, row_id))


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
    values = outage_records.available(session, plant, hours)
    return [AvailableOut(start=hour, mw=mw) for hour, mw in zip(hours, values, strict=True)]


@router.get("/plants/{row_id}/income")
def income(row_id: int, day: date, user: CurrentUser, session: SessionDep) -> IncomeOut:
    """An estimate: the energy of a market day at the day-ahead price."""
    plant = records.get_own(session, Plant, row_id, user)
    return IncomeOut.model_validate(day_income(session, plant, day))


def _name(session: SessionDep, user_id: int | None) -> str | None:
    user = session.get(User, user_id) if user_id else None
    return user.name if user else None


def _out(session: SessionDep, plan: Plan, limit: list[float]) -> PlanOut:
    # an old version is history: nothing is to be done about it
    current = plan.state is not PlanState.CANCELLED
    issues = plan_versions.check(plan, limit, utc_now()) if current else []
    return PlanOut(
        id=plan.id,
        plant_id=plan.plant_id,
        day=plan.day,
        version=plan.version,
        state=plan.state,
        source=plan.source,
        note=plan.note,
        created_at=plan.created_at,
        created_by=_name(session, plan.created_by_id),
        approved_at=plan.approved_at,
        approved_by=_name(session, plan.approved_by_id),
        total_mwh=sum(hour.mw for hour in plan.hours),
        hours=[
            PlanHourOut(hour=hour.hour, mw=hour.mw, available_mw=most)
            for hour, most in zip(plan.hours, limit, strict=True)
        ],
        issues=[IssueOut.model_validate(issue) for issue in issues],
        exports=[
            ExportOut.model_validate(
                (row.after or {}) | {"at": row.at, "by": _name(session, row.user_id)}
            )
            for row in plan_versions.exports(session, plan)
        ],
    )


def _own(session: SessionDep, plan_id: int, user: User) -> tuple[Plan, Plant]:
    plan = records.get_own(session, Plan, plan_id, user)
    return plan, records.get_own(session, Plant, plan.plant_id, user)


def _one(session: SessionDep, plan: Plan, plant: Plant) -> PlanOut:
    return _out(session, plan, outage_records.availability(session, plant, plan.day))


@router.get("/plans")
def plans(plant_id: int, day: date, user: CurrentUser, session: SessionDep) -> list[PlanOut]:
    """Every version of a plant's plan for a day, newest first."""
    plant = records.get_own(session, Plant, plant_id, user)
    limit = outage_records.availability(session, plant, day)
    return [_out(session, plan, limit) for plan in plan_versions.plans_of(session, plant, day)]


@router.post("/plans", status_code=status.HTTP_201_CREATED)
def create_plan(data: PlanIn, user: OperatorUser, session: SessionDep) -> PlanOut:
    plant = records.get_own(session, Plant, data.plant_id, user)
    plan = plan_versions.create(session, plant, data.day, data.source, user, data.copy_of)
    return _one(session, plan, plant)


@router.put("/plans/{row_id}")
def change_plan(row_id: int, data: PlanChange, user: OperatorUser, session: SessionDep) -> PlanOut:
    plan, plant = _own(session, row_id, user)
    note = (data.note or "").strip() or None
    return _one(session, plan_versions.change(session, plant, plan, data.mw, note, user), plant)


@router.post("/plans/{row_id}/approve")
def approve_plan(row_id: int, user: OperatorUser, session: SessionDep) -> PlanOut:
    plan, plant = _own(session, row_id, user)
    return _one(session, plan_versions.approve(session, plant, plan, user), plant)


@router.post("/plans/{row_id}/file")
def export_plan(row_id: int, user: OperatorUser, session: SessionDep) -> Response:
    """KGÜP of the plant's settlement unit. POST, because it is written down."""
    plan, plant = _own(session, row_id, user)
    name, content = plan_versions.export(session, plant, plan, user)
    headers = {"Content-Disposition": f'attachment; filename="{name}"'}
    return Response(content, media_type="text/csv; charset=utf-8", headers=headers)
