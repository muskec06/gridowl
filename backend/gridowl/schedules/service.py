# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Gives the schedule (KGÜP) and the availability (EAK) of a unit to the system operator, when a
person says so."""

import hashlib
import json
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.connectors import outbox
from gridowl.connectors import service as connectors
from gridowl.connectors.base import (
    AvailableHour,
    ConnectorError,
    Participant,
    ScheduleGateway,
    Shortfall,
    WriteMode,
)
from gridowl.connectors.models import ConnectorAccount, ConnectorKind
from gridowl.connectors.outbox import GOOD, OPEN, SendState, state_of
from gridowl.core.errors import Problem
from gridowl.core.models import User
from gridowl.core.time import day_hours, day_start, utc_now
from gridowl.generation import service as generation
from gridowl.generation.service import OutageReason, UnitHour
from gridowl.metering import service as metering
from gridowl.metering.models import Direction, Party, SettlementUnit
from gridowl.offers import service as offers
from gridowl.schedules import instructions
from gridowl.schedules.models import NoticeKind, ScheduleSending
from gridowl.settings import Settings

# local time of the day before delivery (docs/integrations/tpys-dgp.md)
WINDOWS = {
    NoticeKind.AVAILABILITY: (timedelta(hours=9), timedelta(hours=15, minutes=30)),
    NoticeKind.SCHEDULE: (timedelta(hours=14), timedelta(hours=15, minutes=30)),
}
DAY = timedelta(days=1)
# the other reasons of an outage have no counterpart in TPYS: a person names one
REASONS = {OutageReason.WATER: Shortfall.SOURCE}


@dataclass(frozen=True)
class Wanted:
    """What should be at TPYS."""

    megawatts: list[Decimal]
    sources: list[int]
    hours: list[UnitHour]  # of an EAK, with what is lacking

    @property
    def needs_reason(self) -> bool:
        return any(reason not in REASONS for hour in self.hours for reason in hour.lacking)


@dataclass(frozen=True)
class Schedule:
    megawatts: list[float]  # production positive, consumption negative
    at_tpys: bool


@dataclass(frozen=True)
class Preview:
    wanted: Wanted
    held: tuple[Decimal, ...] | None
    limit: tuple[Decimal, ...] | None  # the EAK that TPYS holds, for a KGÜP
    justified: bool  # the window has closed: an EAK changes only with an explanation
    fixed: int  # first hours that keep what TPYS holds, because they have begun
    below: list[int]  # periods whose EAK would be lower than the KGÜP that TPYS holds
    problems: list[str]
    seen: str  # stands for everything above; sending asks for it again


def kinds(session: Session, unit: SettlementUnit) -> list[NoticeKind]:
    """What is notified for the unit. A plant takes part only if its setting says so (D-015)."""
    if unit.direction is Direction.CONSUMPTION:
        return [NoticeKind.SCHEDULE]
    if generation.notifying(session, unit.id):
        return [NoticeKind.AVAILABILITY, NoticeKind.SCHEDULE]
    return []


def wanted(session: Session, unit: SettlementUnit, day: date, kind: NoticeKind) -> Wanted:
    """From the versions that a person approved, and the outages."""
    if kind not in kinds(session, unit):
        raise Problem("no_schedule", "this is not notified for the unit")
    if kind is NoticeKind.AVAILABILITY:
        plants = generation.notifying(session, unit.id)
        hours = generation.unit_availability(session, plants, day)
        return Wanted([hour.megawatts for hour in hours], [], hours)
    if unit.direction is Direction.CONSUMPTION:
        offer = offers.approved(session, unit, day)
        if offer is None:
            raise Problem("send_nothing", "there is no approved offer")
        return Wanted(offers.mean_power(offer, unit), [offer.id], [])
    plans = generation.unit_plans(session, unit, day)
    return Wanted(generation.total_mw(plans), [plan.id for plan in plans], [])


def latest(
    session: Session, unit: SettlementUnit, day: date, kind: NoticeKind
) -> ScheduleSending | None:
    query = select(ScheduleSending).where(
        ScheduleSending.settlement_unit_id == unit.id,
        ScheduleSending.day == day,
        ScheduleSending.kind == kind,
    )
    return session.scalars(query.order_by(ScheduleSending.id.desc())).first()


def _floats(values: Sequence[Decimal]) -> list[float]:
    return [float(value) for value in values]


def _account(session: Session, unit: SettlementUnit, day: date) -> tuple[ConnectorAccount, Party]:
    """The connection of the participant that acts for the unit on the day."""
    party = session.get_one(Party, metering.acting_party_id(session, unit, day))
    account = connectors.market_account(session, party.id, ConnectorKind.TPYS)
    if account is None:
        raise Problem("no_tpys", "the participant has no connection to TPYS")
    return account, party


@contextmanager
def _tpys(
    session: Session, account: ConnectorAccount, settings: Settings, mode: WriteMode
) -> Generator[ScheduleGateway]:
    try:
        with connectors.schedule_gateway(account, settings, mode) as gateway:
            yield gateway
    finally:
        session.commit()  # keeps the health note, after an error too


def _identity(unit: SettlementUnit, party: Party, kind: NoticeKind) -> str | None:
    """What is missing in the master data to write the message."""
    if not unit.code:
        return "unit_code_missing"
    if kind is NoticeKind.AVAILABILITY:
        return None if unit.tpys_number else "tpys_number_missing"
    return None if party.code and party.role else "party_identity_missing"


def _held(
    gateway: ScheduleGateway, unit: SettlementUnit, day: date, kind: NoticeKind
) -> tuple[Decimal, ...] | None:
    read = gateway.schedules if kind is NoticeKind.SCHEDULE else gateway.availabilities
    return read(day).get(unit.code or "")


def _begun(day: date, now: datetime) -> int:
    """How many hours of the day have begun."""
    return sum(1 for hour in day_hours(day) if hour <= now)


def _justified(day: date, kind: NoticeKind, now: datetime) -> bool:
    """Between the end of the window and the end of the day a stored EAK can still be changed."""
    closed = day_start(day - DAY) + WINDOWS[kind][1]
    return kind is NoticeKind.AVAILABILITY and closed <= now < day_start(day + DAY)


def _keeping(want: Wanted, held: Sequence[Decimal], begun: int) -> Wanted:
    """What has begun stays as TPYS holds it."""
    hours = list(want.hours)
    for i in range(begun):
        installed = hours[i].megawatts + sum(hours[i].lacking.values())
        if held[i] != hours[i].megawatts:
            missing = max(installed - held[i], Decimal(0))
            hours[i] = UnitHour(held[i], {None: missing} if missing else {})
    return Wanted([hour.megawatts for hour in hours], want.sources, hours)


def _covers(
    held: Sequence[Decimal] | Sequence[float], want: Wanted, day: date, kind: NoticeKind
) -> bool:
    """Whether these are the numbers wanted, as far as they can still be changed."""
    first = _begun(day, utc_now()) if kind is NoticeKind.AVAILABILITY else 0
    return [float(mw) for mw in held[first:]] == _floats(want.megawatts[first:])


def _look(
    gateway: ScheduleGateway,
    unit: SettlementUnit,
    party: Party,
    day: date,
    kind: NoticeKind,
    want: Wanted,
) -> Preview:
    """Asks TPYS what stands in the way."""
    held, now = _held(gateway, unit, day, kind), utc_now()
    justified = _justified(day, kind, now)
    fixed = _begun(day, now) if justified else 0
    if fixed and held:
        want = _keeping(want, held, fixed)
    limit, below = None, list[int]()
    if kind is NoticeKind.AVAILABILITY:
        plan = _held(gateway, unit, day, NoticeKind.SCHEDULE)
        pairs = enumerate(zip(want.megawatts, plan, strict=True), start=1) if plan else ()
        below = [period for period, (mw, planned) in pairs if mw < planned and period > fixed]
    elif unit.direction is Direction.GENERATION:
        limit = _held(gateway, unit, day, NoticeKind.AVAILABILITY)
    problems: list[str] = []
    opens, closes = (day_start(day - DAY) + edge for edge in WINDOWS[kind])
    if justified and held is None:
        problems.append("eak_nothing_stored")
    elif not justified and not opens <= now < closes:
        problems.append("send_closed")
    if missing := _identity(unit, party, kind):
        problems.append(missing)
    if held == tuple(want.megawatts):
        problems.append("send_same")
    if limit and any(mw > top for mw, top in zip(want.megawatts, limit, strict=True)):
        problems.append("schedule_above_eak")
    everything = [
        [str(mw.normalize()) for mw in values] if values else None
        for values in (want.megawatts, held, limit)
    ]
    lacking = [
        sorted((reason or "", str(mw.normalize())) for reason, mw in hour.lacking.items())
        for hour in want.hours
    ]
    text = json.dumps([kind, everything, lacking, want.sources, justified])
    return Preview(
        wanted=want,
        held=held,
        limit=limit,
        justified=justified,
        fixed=fixed,
        below=below,
        problems=problems,
        seen=hashlib.sha256(text.encode()).hexdigest(),
    )


def preview(
    session: Session, unit: SettlementUnit, day: date, kind: NoticeKind, settings: Settings
) -> Preview:
    """What would be sent and what TPYS holds now. Changes nothing."""
    account, party = _account(session, unit, day)
    want = wanted(session, unit, day, kind)
    row = latest(session, unit, day, kind)
    with _tpys(session, account, settings, WriteMode.PREPARE) as gateway:
        found = _look(gateway, unit, party, day, kind, want)
    if row and row.state in OPEN:
        found.problems.insert(0, "send_open")
    return found


def _row(
    account: ConnectorAccount,
    unit: SettlementUnit,
    party: Party,
    day: date,
    kind: NoticeKind,
    want: Wanted,
    user: User,
    *,
    found: bool,
) -> ScheduleSending:
    return ScheduleSending(
        organization_id=unit.organization_id,
        connector_account_id=account.id,
        settlement_unit_id=unit.id,
        party_id=party.id,
        day=day,
        kind=kind,
        state=SendState.SENDING,
        started_at=utc_now(),
        started_by_id=user.id,
        found=found,
        megawatts=_floats(want.megawatts),
        before=None,
        sources=want.sources,
    )


def _give(
    gateway: ScheduleGateway,
    unit: SettlementUnit,
    party: Party,
    row: ScheduleSending,
    want: Wanted,
) -> None:
    if row.kind is NoticeKind.SCHEDULE:
        if not unit.code or not party.code or not party.role:
            raise ValueError("the unit or the participant has no code")
        sender = Participant(party.code, party.role)
        gateway.send_schedules(row.day, sender, {unit.code: want.megawatts})
        return
    if not unit.tpys_number:
        raise ValueError("the unit has no number")
    hours: list[AvailableHour] = []
    for hour in want.hours:
        lacking: dict[Shortfall, Decimal] = {}
        for outage, mw in hour.lacking.items():
            why = REASONS.get(outage) if outage else None
            why = why or row.reason
            if why is None:
                raise ValueError("a shortfall without a reason")
            lacking[why] = lacking.get(why, Decimal(0)) + mw
        hours.append(AvailableHour(hour.megawatts, lacking))
    gateway.send_availability(row.day, unit.tpys_number, hours, row.explanation)


def _compare(row: ScheduleSending, held: Sequence[Decimal] | None) -> bool:
    row.checked_at = utc_now()
    return held is not None and _floats(held) == row.megawatts


def send(
    session: Session,
    unit: SettlementUnit,
    day: date,
    kind: NoticeKind,
    seen: str,
    typed_total: Decimal,
    reason: Shortfall | None,
    explanation: str | None,
    user: User,
    settings: Settings,
) -> ScheduleSending:
    """Sends what the person saw and confirmed by typing its total in MWh; anything else is
    refused. The reason stands for every shortfall that the outages do not explain to TPYS."""
    account, party = _account(session, unit, day)
    if account.mode is not WriteMode.APPROVE:
        raise Problem("connector_prepare_only", "the connection only prepares files")
    want = wanted(session, unit, day, kind)
    row = _row(account, unit, party, day, kind, want, user, found=False)
    outbox.claim(session, row)

    with _tpys(session, account, settings, WriteMode.APPROVE) as gateway:
        try:
            found = _look(gateway, unit, party, day, kind, want)
            if found.problems:
                raise Problem(found.problems[0], "TPYS would not take it")
            if found.seen != seen:
                raise Problem("send_changed", "something has changed meanwhile")
            want = found.wanted
            if want.needs_reason and reason is None:
                raise Problem("reason_missing", "TPYS asks why", status=422, field="reason")
            if found.justified and not explanation:
                text = "a change after the window needs an explanation"
                raise Problem("explanation_missing", text, status=422, field="explanation")
            if typed_total != sum(want.megawatts):
                text = "the total does not match"
                raise Problem("send_total", text, status=422, field="total_mwh")
        except (Problem, ConnectorError):
            outbox.withdraw(session, row)
            raise
        row.before = _floats(found.held) if found.held else None
        row.megawatts = _floats(want.megawatts)
        row.reason = reason if want.needs_reason else None
        row.explanation = explanation if found.justified else None
        outbox.transmit(
            session,
            row,
            user,
            utc_now(),
            give=lambda: _give(gateway, unit, party, row, want),
            compare=lambda: _compare(row, _held(gateway, unit, day, kind)),
        )
    return row


def _wanted_now(
    session: Session, unit: SettlementUnit, day: date, kind: NoticeKind
) -> Wanted | None:
    try:
        return wanted(session, unit, day, kind)
    except Problem:
        return None


def check(
    session: Session,
    unit: SettlementUnit,
    day: date,
    kind: NoticeKind,
    user: User,
    settings: Settings,
) -> ScheduleSending | None:
    """Reads TPYS and brings the last sending up to date. What somebody uploaded there by hand is
    found too."""
    account, party = _account(session, unit, day)
    row, now = latest(session, unit, day, kind), utc_now()
    if row and state_of(row, now) is SendState.SENDING:
        raise Problem("send_running", "it is being sent just now")
    with _tpys(session, account, settings, WriteMode.PREPARE) as gateway:
        held = _held(gateway, unit, day, kind)
    want = _wanted_now(session, unit, day, kind)
    if (
        want
        and held is not None
        and _covers(held, want, day, kind)
        and (row is None or (row.state not in OPEN and row.megawatts != _floats(held)))
    ):
        row = _row(account, unit, party, day, kind, want, user, found=True)
        row.megawatts = _floats(held)
        session.add(row)
        _compare(row, held)
        outbox.finish(session, row, SendState.CONFIRMED, user)
        return row
    if row is None:
        return None
    same = _compare(row, held)
    untouched = (_floats(held) if held else None) == row.before
    outbox.settle(session, row, user, now, same=same, untouched=untouched)
    return row


def at_tpys(session: Session, unit: SettlementUnit, day: date, kind: NoticeKind) -> datetime | None:
    """When TPYS was last seen to hold what is approved now; None if it was not."""
    row, want = latest(session, unit, day, kind), _wanted_now(session, unit, day, kind)
    if row is None or want is None or row.state is not SendState.CONFIRMED:
        return None
    return row.checked_at if _covers(row.megawatts, want, day, kind) else None


def sends(session: Session, unit: SettlementUnit, day: date) -> bool:
    """Whether a person can send the unit's notices; otherwise files are the way."""
    party_id = metering.acting_party_id(session, unit, day)
    account = connectors.market_account(session, party_id, ConnectorKind.TPYS)
    return account is not None and account.enabled and account.mode is not WriteMode.PREPARE


def complete_at(session: Session, unit: SettlementUnit, day: date) -> datetime | None:
    """When TPYS was seen to hold everything that is notified for the unit; None if it does not."""
    seen = [at_tpys(session, unit, day, kind) for kind in kinds(session, unit)]
    moments = [moment for moment in seen if moment]
    return max(moments) if moments and len(moments) == len(seen) else None


def trouble(
    session: Session, organization_id: int, first: date, now: datetime
) -> list[tuple[SettlementUnit, date]]:
    """Units and days from the first on whose last sending did not end well."""
    query = (
        select(ScheduleSending.settlement_unit_id, ScheduleSending.day, ScheduleSending.kind)
        .where(ScheduleSending.organization_id == organization_id, ScheduleSending.day >= first)
        .distinct()
    )
    found: dict[tuple[int, date], SettlementUnit] = {}
    for unit_id, day, kind in session.execute(query):
        unit = session.get_one(SettlementUnit, unit_id)
        row = latest(session, unit, day, kind)
        if row and state_of(row, now) not in GOOD:
            found[unit_id, day] = unit
    return [(unit, day) for (_, day), unit in sorted(found.items(), key=lambda item: item[0])]


def outdated(session: Session, organization_id: int, day: date) -> list[ScheduleSending]:
    """EAKs of the day that TPYS holds, while the outages say something else by now."""
    query = select(ScheduleSending.settlement_unit_id).where(
        ScheduleSending.organization_id == organization_id,
        ScheduleSending.day == day,
        ScheduleSending.kind == NoticeKind.AVAILABILITY,
    )
    found: list[ScheduleSending] = []
    for unit_id in session.scalars(query.distinct().order_by(ScheduleSending.settlement_unit_id)):
        unit = session.get_one(SettlementUnit, unit_id)
        row = latest(session, unit, day, NoticeKind.AVAILABILITY)
        if (
            row
            and row.state is SendState.CONFIRMED
            and _wanted_now(session, unit, day, NoticeKind.AVAILABILITY)
            and at_tpys(session, unit, day, NoticeKind.AVAILABILITY) is None
        ):
            found.append(row)
    return found


def final(session: Session, unit: SettlementUnit, day: date) -> Schedule | None:
    """The KGÜP that counts: what TPYS was seen to hold, else what was approved here."""
    row = latest(session, unit, day, NoticeKind.SCHEDULE)
    if row and row.state is SendState.CONFIRMED:
        return Schedule(row.megawatts, at_tpys=True)
    want = _wanted_now(session, unit, day, NoticeKind.SCHEDULE)
    return Schedule(_floats(want.megawatts), at_tpys=False) if want else None


def instructed(session: Session, unit: SettlementUnit, day: date) -> list[float]:
    """MWh per hour by which the system operator moved the unit; less is negative. Every
    instruction is taken as carried out."""
    return instructions.mean_change(instructions.of_day(session, unit, day), day)
