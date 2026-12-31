# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Plan of a plant for a delivery day: make, change, approve, make the KGÜP file. Nothing here
leaves the system."""

import hashlib
import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from gridowl.connectors import tpys_files
from gridowl.core import audit, records
from gridowl.core.errors import Problem
from gridowl.core.export import plain_name
from gridowl.core.models import AuditLog, User
from gridowl.core.time import day_hours, market_day_period, utc_now
from gridowl.generation.models import Plan, PlanHour, PlanSource, PlanState
from gridowl.generation.outages import availability
from gridowl.metering.models import Plant, SettlementUnit


@dataclass(frozen=True)
class Issue:
    code: str
    blocking: bool
    periods: list[int] = field(default_factory=list[int])


def _most(available_mw: float) -> int:
    """Whole tenths of a MW a plan may hold: down, never above what is available."""
    return math.floor(available_mw * 10 + 1e-6)


def plans_of(session: Session, plant: Plant, day: date) -> list[Plan]:
    """Every version, newest first."""
    query = (
        select(Plan)
        .where(Plan.plant_id == plant.id, Plan.day == day)
        .options(selectinload(Plan.hours))
        .order_by(Plan.version.desc())
    )
    return list(session.scalars(query))


def approved(session: Session, plant: Plant, day: date) -> Plan | None:
    """The version that counts."""
    versions = plans_of(session, plant, day)
    return next((plan for plan in versions if plan.state is PlanState.APPROVED), None)


def _snapshot(plan: Plan) -> dict[str, Any]:
    return records.snapshot(plan) | {"mw": [hour.mw for hour in plan.hours]}


def _record(
    session: Session, action: str, plan: Plan, user: User, before: dict[str, Any] | None
) -> None:
    audit.record(session, action, "plan", plan.id, user=user, before=before, after=_snapshot(plan))


def _cancel(session: Session, plan: Plan, user: User) -> None:
    before = _snapshot(plan)
    plan.state = PlanState.CANCELLED
    session.flush()
    _record(session, "cancel", plan, user, before)


def _start(
    session: Session, plant: Plant, day: date, source: PlanSource, original: Plan | None
) -> list[int]:
    """Tenths of a MW a new version begins with."""
    most = [_most(mw) for mw in availability(session, plant, day)]
    if source is PlanSource.MANUAL:
        return [0] * len(most)
    if source is PlanSource.AVAILABLE:
        return most
    if source is PlanSource.YESTERDAY:
        versions = plans_of(session, plant, day - timedelta(days=1))
        original = next(
            (plan for plan in versions if plan.state is PlanState.APPROVED),
            next((plan for plan in versions if plan.state is PlanState.DRAFT), None),
        )
    if original is None:
        raise Problem("no_plan", "there is no plan to start from")
    return [min(hour.tenths, top) for hour, top in zip(original.hours, most, strict=True)]


def create(
    session: Session,
    plant: Plant,
    day: date,
    source: PlanSource,
    user: User,
    copy_of: int | None = None,
) -> Plan:
    """A new draft; an open draft of the same day is cancelled, an approved version stays."""
    if day <= market_day_period(utc_now())[0]:
        raise Problem("day_passed", "the delivery day has begun", field="day")
    versions = plans_of(session, plant, day)
    original = next((plan for plan in versions if plan.id == copy_of), None)
    start = _start(session, plant, day, source, original)
    for older in versions:
        if older.state is PlanState.DRAFT:
            _cancel(session, older, user)
    plan = Plan(
        organization_id=plant.organization_id,
        plant_id=plant.id,
        day=day,
        version=versions[0].version + 1 if versions else 1,
        state=PlanState.DRAFT,
        source=source,
        created_by_id=user.id,
        hours=[
            PlanHour(hour=hour, tenths=value)
            for hour, value in zip(day_hours(day), start, strict=True)
        ],
    )
    session.add(plan)
    session.flush()
    _record(session, "create", plan, user, None)
    session.commit()
    return plan


def check(plan: Plan, limit: Sequence[float], now: datetime) -> list[Issue]:
    """What stands against the plan. An outage may have come after it was made."""
    issues: list[Issue] = []
    if plan.day <= market_day_period(now)[0]:
        issues.append(Issue("day_passed", blocking=True))
    over = [
        period
        for period, (hour, mw) in enumerate(zip(plan.hours, limit, strict=True), start=1)
        if hour.tenths > _most(mw)
    ]
    if over:
        issues.append(Issue("above_available", blocking=True, periods=over))
    if not any(hour.tenths for hour in plan.hours):
        issues.append(Issue("empty", blocking=False))
    return issues


def _refuse_blocked(session: Session, plant: Plant, plan: Plan) -> None:
    found = check(plan, availability(session, plant, plan.day), utc_now())
    blocking = next((issue for issue in found if issue.blocking), None)
    if blocking:
        raise Problem(f"plan_{blocking.code}", "the plan has errors")


def _open_draft(plan: Plan) -> None:
    if plan.state is not PlanState.DRAFT:
        raise Problem("not_a_draft", "only a draft can change; make a new version")


def change(
    session: Session,
    plant: Plant,
    plan: Plan,
    megawatts: Sequence[float],
    note: str | None,
    user: User,
) -> Plan:
    _open_draft(plan)
    if len(megawatts) != len(plan.hours):
        raise Problem("hours_incomplete", "a plan has one value per hour", field="mw")
    tenths = [round(mw * 10) for mw in megawatts]
    limit = availability(session, plant, plan.day)
    if any(value > _most(mw) for value, mw in zip(tenths, limit, strict=True)):
        raise Problem("plan_above_available", "more than the plant can give", field="mw")
    before = _snapshot(plan)
    for hour, value in zip(plan.hours, tenths, strict=True):
        hour.tenths = value
    plan.note = note
    session.flush()
    if _snapshot(plan) != before:
        _record(session, "update", plan, user, before)
    session.commit()
    return plan


def approve(session: Session, plant: Plant, plan: Plan, user: User) -> Plan:
    """The draft becomes the version that counts. A person does this, never a job."""
    _open_draft(plan)
    audit.refuse_own(session, "plan", plan.id, user)
    _refuse_blocked(session, plant, plan)
    former = approved(session, plant, plan.day)
    if former:
        _cancel(session, former, user)
    before = _snapshot(plan)
    plan.state = PlanState.APPROVED
    plan.approved_at, plan.approved_by_id = utc_now(), user.id
    session.flush()
    _record(session, "approve", plan, user, before)
    session.commit()
    return plan


def notifying(session: Session, unit_id: int) -> list[Plant]:
    query = select(Plant).where(Plant.settlement_unit_id == unit_id, Plant.schedule_notification)
    return list(session.scalars(query.order_by(Plant.id)))


def unit_plans(session: Session, unit: SettlementUnit, day: date) -> list[Plan]:
    """The approved plan of every plant that counts for the unit's KGÜP; refused if one lacks."""
    counted: list[Plan] = []
    for plant in notifying(session, unit.id):
        plan = approved(session, plant, day)
        if plan is None:
            raise Problem("unit_plan_missing", "a plant of the unit has no approved plan")
        _refuse_blocked(session, plant, plan)
        counted.append(plan)
    return counted


def total_mw(counted: Sequence[Plan]) -> list[Decimal]:
    """The unit's schedule: the sum of its plants."""
    return [
        Decimal(sum(hour.tenths for hour in hours)) / 10
        for hours in zip(*(plan.hours for plan in counted), strict=True)
    ]


def export(session: Session, plant: Plant, plan: Plan, user: User) -> tuple[str, bytes]:
    """Name and content of the KGÜP file of the plant's settlement unit: the sum of its plants. A
    person uploads it; that it was made is written down before it is handed over."""
    if plan.state is not PlanState.APPROVED:
        raise Problem("not_approved", "only the approved version becomes a file")
    if not plant.schedule_notification:
        raise Problem("no_schedule", "no schedule is notified for this plant")
    unit = session.get(SettlementUnit, plant.settlement_unit_id or 0)
    if unit is None or not unit.code:
        raise Problem("unit_code_missing", "the settlement unit has no EIC code")
    counted = unit_plans(session, unit, plan.day)
    content = tpys_files.schedule(plan.day, unit.code, total_mw(counted))
    versions = "-".join(f"v{p.version}" for p in counted)
    name = f"KGUP_{plan.day.isoformat()}_{plain_name(unit.name) or unit.id}_{versions}.csv"
    after = {
        "file": name,
        "sha256": hashlib.sha256(content).hexdigest(),
        "plans": [p.id for p in counted],
    }
    for its_plan in counted:
        audit.record(session, "export", "plan", its_plan.id, user=user, after=after)
    session.commit()
    return name, content


def exports(session: Session, plan: Plan) -> list[AuditLog]:
    """The files made with a version, newest first; `after` has file, sha256 and plans."""
    query = (
        select(AuditLog)
        .where(
            AuditLog.organization_id == plan.organization_id,
            AuditLog.object_type == "plan",
            AuditLog.object_id == str(plan.id),
            AuditLog.action == "export",
        )
        .order_by(AuditLog.id.desc())
    )
    return list(session.scalars(query))


@dataclass(frozen=True)
class UnitSchedule:
    """Whether the KGÜP file of a generation unit was made from the plans that count now."""

    unit: SettlementUnit
    plant_id: int  # where to go on: the first plant whose plan is not approved, else the first
    made_at: datetime | None


def schedules(session: Session, organization_id: int, day: date) -> list[UnitSchedule]:
    """Every generation unit with plants that notify a schedule (D-015)."""
    query = (
        select(SettlementUnit)
        .where(
            SettlementUnit.organization_id == organization_id,
            SettlementUnit.id.in_(
                select(Plant.settlement_unit_id).where(Plant.schedule_notification)
            ),
        )
        .order_by(SettlementUnit.id)
    )
    found: list[UnitSchedule] = []
    for unit in session.scalars(query):
        plants = notifying(session, unit.id)
        plans = [approved(session, plant, day) for plant in plants]
        lacking = next((p.id for p, plan in zip(plants, plans, strict=True) if plan is None), None)
        made_at = None
        if lacking is None and plans[0]:
            ids = [plan.id for plan in plans if plan]
            made = exports(session, plans[0])
            made_at = next((r.at for r in made if r.after and r.after["plans"] == ids), None)
        found.append(UnitSchedule(unit, lacking or plants[0].id, made_at))
    return found
