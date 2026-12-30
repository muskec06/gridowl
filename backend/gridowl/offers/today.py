# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The daily loop of a delivery day: which steps are done, and until when they should be."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.connectors import service as connectors
from gridowl.connectors.base import WriteMode
from gridowl.core import audit, records
from gridowl.core.models import User
from gridowl.core.time import MARKET_TZ, day_start, to_utc
from gridowl.forecast import service as forecast
from gridowl.forecast.models import Method
from gridowl.generation import service as generation
from gridowl.metering import service as metering
from gridowl.metering.models import SettlementUnit
from gridowl.offers import sending, service
from gridowl.offers.files import FileKind
from gridowl.offers.models import LoopDeadlines, OfferState
from gridowl.schedules import service as schedules

DAY = timedelta(days=1)
READINGS_WINDOW = 7 * DAY  # the hours a forecast leans on most

Clock = Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]


class Step(StrEnum):
    READINGS = "readings"
    FORECAST = "forecast"
    PREPARED = "prepared"
    APPROVED = "approved"
    EXPORTED = "exported"
    SENT = "sent"  # in place of the file, where the connection may send
    SCHEDULED = "scheduled"  # the KGÜP file
    NOTIFIED = "notified"  # KGÜP, and EAK of a plant, at TPYS: where the connection may send


class Deadlines(BaseModel):
    """Starting values leave time between the 10:30 forecast and noon; every organization sets its
    own."""

    model_config = ConfigDict(from_attributes=True)

    readings: Clock = "10:00"
    forecast: Clock = "10:45"
    prepared: Clock = "11:30"
    approved: Clock = "12:00"
    exported: Clock = "12:15"
    scheduled: Clock = "15:00"  # the notification window closes at 15:30


@dataclass(frozen=True)
class StepState:
    step: Step
    done: bool
    at: datetime | None  # when it was done, where that is one moment
    due_at: datetime
    lacking_hours: int = 0  # readings: hours with a value missing or only stood in for
    simple: bool = False  # forecast: made without a model


def _row(session: Session, organization_id: int) -> LoopDeadlines | None:
    query = select(LoopDeadlines).where(LoopDeadlines.organization_id == organization_id)
    return session.scalar(query)


def deadlines_of(session: Session, organization_id: int) -> Deadlines:
    row = _row(session, organization_id)
    return Deadlines.model_validate(row) if row else Deadlines()


def set_deadlines(session: Session, data: Deadlines, user: User) -> Deadlines:
    row = _row(session, user.organization_id)
    before = records.snapshot(row) if row else None
    if row is None:
        row = LoopDeadlines(organization_id=user.organization_id, **data.model_dump())
        session.add(row)
    else:
        for name, value in data.model_dump().items():
            setattr(row, name, value)
    session.flush()
    after = records.snapshot(row)
    audit.record(session, "update", "loop_deadlines", row.id, user=user, before=before, after=after)
    session.commit()
    return data


def due_at(day: date, clock: str) -> datetime:
    """The moment of a target time for a delivery day."""
    return to_utc(datetime.combine(day - DAY, time.fromisoformat(clock), MARKET_TZ))


def steps(
    session: Session, unit: SettlementUnit, day: date, deadlines: Deadlines, now: datetime
) -> list[StepState]:
    """The steps in order. Of a past day the readings are judged as of its beginning."""
    moment = min(now, day_start(day))
    until = metering.portfolio(session, unit, moment, moment, moment).known_until
    known = metering.portfolio(session, unit, until - READINGS_WINDOW, until, moment).hours
    lacking = int((known["mwh"].isna() | (known["filled"] > 0)).sum())

    run = forecast.latest(session, unit, day)
    versions = service.offers_of(session, unit, day)
    prepared = next((offer for offer in versions if offer.state is not OfferState.CANCELLED), None)
    approved = next((offer for offer in versions if offer.state is OfferState.APPROVED), None)
    files = service.exports(session, approved) if approved else []
    party_id = metering.acting_party_id(session, unit, day)
    account = connectors.market_account(session, party_id)
    sends = account is not None and account.enabled and account.mode is not WriteMode.PREPARE
    last = sending.latest(session, party_id, day) if approved else None
    sent = last if last and approved and sending.at_market(last, approved) else None

    def made(kind: FileKind) -> datetime | None:
        return next((row.at for row in files if row.after and row.after["kind"] == kind), None)

    exported, scheduled = made(FileKind.HOURLY_OFFER), made(FileKind.SCHEDULE)
    return [
        StepState(
            Step.READINGS,
            done=not known.empty and lacking == 0,
            at=None,
            due_at=due_at(day, deadlines.readings),
            lacking_hours=lacking,
        ),
        StepState(
            Step.FORECAST,
            done=run is not None,
            at=run.issued_at if run else None,
            due_at=due_at(day, deadlines.forecast),
            simple=run is not None and run.method is not Method.MODEL,
        ),
        StepState(
            Step.PREPARED,
            done=prepared is not None,
            at=prepared.created_at if prepared else None,
            due_at=due_at(day, deadlines.prepared),
        ),
        StepState(
            Step.APPROVED,
            done=approved is not None,
            at=approved.approved_at if approved else None,
            due_at=due_at(day, deadlines.approved),
        ),
        StepState(
            Step.SENT if sends else Step.EXPORTED,
            done=(sent if sends else exported) is not None,
            at=(sent.checked_at if sent else None) if sends else exported,
            due_at=due_at(day, deadlines.exported),
        ),
        _scheduled(session, unit, day, deadlines, scheduled),
    ]


def _scheduled(
    session: Session,
    unit: SettlementUnit,
    day: date,
    deadlines: Deadlines,
    file_at: datetime | None,
) -> StepState:
    due = due_at(day, deadlines.scheduled)
    if schedules.sends(session, unit, day):
        at = schedules.complete_at(session, unit, day)
        return StepState(Step.NOTIFIED, done=at is not None, at=at, due_at=due)
    return StepState(Step.SCHEDULED, done=file_at is not None, at=file_at, due_at=due)


def plant_steps(
    session: Session, organization_id: int, day: date, deadlines: Deadlines
) -> list[tuple[generation.UnitSchedule, StepState]]:
    """The one step of a generation unit whose plants notify a schedule."""
    return [
        (found, _scheduled(session, found.unit, day, deadlines, found.made_at))
        for found in generation.schedules(session, organization_id, day)
    ]
