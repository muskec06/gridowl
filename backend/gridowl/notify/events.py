# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Looks at the state of an organization and says what people should know now.

The same events are found again as long as they are true; service.py tells each person once."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from gridowl.backup import service as backup
from gridowl.connectors import service as connectors
from gridowl.core.time import day_start, market_day_period
from gridowl.field import service as field
from gridowl.forecast import service as forecast
from gridowl.forecast.models import Method
from gridowl.generation import service as generation
from gridowl.jobs import service as jobs
from gridowl.metering import service as metering
from gridowl.metering.models import Party, SettlementUnit
from gridowl.notify.models import Kind
from gridowl.offers import sending
from gridowl.offers import service as offers
from gridowl.offers import today as loop
from gridowl.schedules import service as schedules
from gridowl.settings import Settings
from gridowl.settlement import service as settlement
from gridowl.system import service as system

NEAR = timedelta(hours=1)  # before a target time, as the page "Today" shows it


@dataclass(frozen=True)
class Event:
    kind: Kind
    subject: str
    data: dict[str, Any]
    admins_only: bool = False


def _notice(session: Session, unit: SettlementUnit, day: date) -> dict[str, Any]:
    about: dict[str, Any] = {"unit": unit.name, "unit_id": unit.id, "day": day.isoformat()}
    plants = generation.notifying(session, unit.id)
    if plants:
        about["plant_id"] = plants[0].id
    return about


def current(session: Session, organization_id: int, now: datetime) -> list[Event]:
    today = market_day_period(now)[0]
    tomorrow = today + timedelta(days=1)
    targets = loop.deadlines_of(session, organization_id)
    found: list[Event] = []

    offer_due = loop.due_at(tomorrow, targets.approved)
    for unit in forecast.units(session, organization_id):
        about = {"unit": unit.name, "unit_id": unit.id, "day": tomorrow.isoformat()}
        run = forecast.latest(session, unit, tomorrow)
        if run and run.issued_at >= day_start(today):
            model = run.method is Method.MODEL
            kind = Kind.FORECAST_READY if model else Kind.FORECAST_FALLBACK
            found.append(Event(kind, str(unit.id), about))
        if now >= offer_due - NEAR and offers.approved(session, unit, tomorrow) is None:
            due = about | {"due_at": offer_due.isoformat()}
            found.append(Event(Kind.OFFER_DUE, str(unit.id), due))

    for row in sending.trouble(session, organization_id, tomorrow, now):
        about = {"day": row.day.isoformat()}
        found.append(Event(Kind.SEND_TROUBLE, f"sending {row.id}", about))

    for unit, day in schedules.trouble(session, organization_id, today, now):
        about = _notice(session, unit, day)
        found.append(Event(Kind.NOTICE_TROUBLE, f"notice {unit.id} {day}", about))
    for day in (today, tomorrow):
        for row in schedules.outdated(session, organization_id, day):
            about = _notice(session, session.get_one(SettlementUnit, row.settlement_unit_id), day)
            found.append(Event(Kind.EAK_OUTDATED, f"eak {row.id}", about))

    for row in settlement.changed_since(session, organization_id, day_start(today)):
        about = {
            "unit": session.get_one(Party, row.party_id).name,
            "party_id": row.party_id,
            "month": row.period.isoformat(),
        }
        found.append(Event(Kind.SETTLEMENT_CHANGED, f"settlement {row.id}", about))

    yesterday = today - timedelta(days=1)
    for row in settlement.left_schedule(session, organization_id, yesterday):
        about = {"unit": row.unit.name, "unit_id": row.unit.id, "day": yesterday.isoformat()}
        found.append(Event(Kind.LEFT_SCHEDULE, f"schedule {row.unit.id} {yesterday}", about))

    for meter, pair in field.apart(session, organization_id, yesterday):
        about = {"unit": meter.name, "day": yesterday.isoformat()}
        found.append(Event(Kind.FIELD_DIFFERS, f"field {meter.id} {pair.day}", about))

    for row in settlement.due(session, organization_id, today):
        about = {"unit": session.get_one(Party, row.party_id).name, "day": row.due_on.isoformat()}
        found.append(Event(Kind.INVOICE_DUE, f"invoice {row.id}", about))
    for row in settlement.short(session, organization_id):
        about = {"unit": session.get_one(Party, row.party_id).name}
        found.append(Event(Kind.COLLATERAL_SHORT, f"collateral {row.party_id}", about))

    # before that hour a late reading is normal and helps nobody to know
    if now >= loop.due_at(tomorrow, targets.readings) - NEAR:
        count = metering.late_meters(session, organization_id, now)
        if count:
            found.append(Event(Kind.READINGS_LATE, "meters", {"count": count}))

    for row in connectors.silent(session, organization_id, now):
        found.append(Event(Kind.SOURCE_SILENT, f"connection {row.id}", {"unit": row.name}))

    found += [
        Event(Kind.JOB_FAILED, kind, {"job": kind})
        for kind in jobs.failed_kinds(session, organization_id, day_start(today))
    ]
    return found


def of_installation(session: Session, settings: Settings, now: datetime) -> list[Event]:
    """For the admins of the organization that runs the installation."""
    found = [
        Event(Kind.SOURCE_SILENT, f"source {row.name}", {"source": row.name}, admins_only=True)
        for row in system.sources(session, settings, now)
        if row.silent
    ]
    if any(disk.tight for disk in system.disks(settings)):
        found.append(Event(Kind.DISK_FULL, "disk", {}, admins_only=True))
    if backup.late(settings, now):
        found.append(Event(Kind.BACKUP_LATE, "backup", {}, admins_only=True))
    return found


def of_jobs(session: Session, organization_id: int, now: datetime) -> list[Event]:
    """Apart from `current`: right after a start the missed runs are still being made up for."""
    kinds = jobs.late_kinds(session, organization_id, now)
    return [Event(Kind.JOB_LATE, "jobs", {"jobs": len(kinds)})] if kinds else []
