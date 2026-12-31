# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Offers of a delivery day: make, change, check, approve. Nothing here leaves the system."""

import hashlib
import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from enum import StrEnum
from typing import Any

import pandas as pd
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from gridowl.core import audit, records
from gridowl.core.errors import Problem
from gridowl.core.models import AuditLog, User
from gridowl.core.time import day_hours, day_start, market_day_period, utc_now
from gridowl.forecast import service as forecast
from gridowl.forecast.models import ForecastRun, Method
from gridowl.market import service as market
from gridowl.metering import service as metering
from gridowl.metering.models import Direction, SettlementUnit
from gridowl.offers import files
from gridowl.offers.files import FileKind, mean_power
from gridowl.offers.given import given_lots
from gridowl.offers.lots import to_lots, to_mwh
from gridowl.offers.models import (
    Offer,
    OfferHour,
    OfferResult,
    OfferSettings,
    OfferSource,
    OfferState,
)

__all__ = ["given_lots", "mean_power", "to_lots", "to_mwh"]  # also for other modules

DAY = timedelta(days=1)
WEEK = 7 * DAY


class Level(StrEnum):
    ERROR = "error"  # blocks the approval
    WARNING = "warning"


@dataclass(frozen=True)
class Issue:
    code: str
    level: Level
    periods: list[int] = field(default_factory=list[int])


@dataclass(frozen=True)
class Comparison:
    """What the 24 hours are held against, in MWh; None where unknown."""

    run: ForecastRun | None
    forecast: list[float | None]
    last_week: list[float | None]


def settings_of(session: Session, organization_id: int) -> OfferSettings:
    """The organization's settings; made on first use."""
    query = select(OfferSettings).where(OfferSettings.organization_id == organization_id)
    row = session.scalar(query)
    if row is None:
        row = OfferSettings(organization_id=organization_id)
        try:
            with session.begin_nested():
                session.add(row)
        except IntegrityError:  # another request made them in between
            row = session.scalars(query).one()
    return row


def offers_of(session: Session, unit: SettlementUnit, day: date) -> list[Offer]:
    """Every version, newest first."""
    query = (
        select(Offer)
        .where(Offer.settlement_unit_id == unit.id, Offer.day == day)
        .options(selectinload(Offer.hours))
        .order_by(Offer.version.desc())
    )
    return list(session.scalars(query))


def nearest_day(session: Session, unit: SettlementUnit, day: date) -> date | None:
    """The day closest to this one that has an offer; of two, the earlier."""
    days = select(Offer.day).where(Offer.settlement_unit_id == unit.id)
    found = [
        session.scalar(days.where(Offer.day < day).order_by(Offer.day.desc()).limit(1)),
        session.scalar(days.where(Offer.day > day).order_by(Offer.day).limit(1)),
    ]
    return min((other for other in found if other), key=lambda o: abs(o - day), default=None)


def approved(session: Session, unit: SettlementUnit, day: date) -> Offer | None:
    """The version that counts."""
    versions = offers_of(session, unit, day)
    return next((offer for offer in versions if offer.state is OfferState.APPROVED), None)


def _record(
    session: Session, action: str, offer: Offer, user: User, before: dict[str, Any] | None
) -> None:
    audit.record(
        session, action, "offer", offer.id, user=user, before=before, after=_snapshot(offer)
    )


def _snapshot(offer: Offer) -> dict[str, Any]:
    return records.snapshot(offer) | {"lots": [hour.lots for hour in offer.hours]}


def _cancel(session: Session, offer: Offer, user: User) -> None:
    before = _snapshot(offer)
    offer.state = OfferState.CANCELLED
    session.flush()
    _record(session, "cancel", offer, user, before)


def _require_ahead(day: date, now: datetime) -> None:
    if day <= market_day_period(now)[0]:
        raise Problem("day_passed", "the delivery day has begun", field="day")


def create(
    session: Session,
    unit: SettlementUnit,
    day: date,
    source: OfferSource,
    user: User,
    lots: Sequence[int] | None = None,
    copy_of: int | None = None,
) -> Offer:
    """A new draft; an open draft of the same day is cancelled, an approved version stays."""
    _require_ahead(day, utc_now())
    versions = offers_of(session, unit, day)
    run_id: int | None = None
    if source is OfferSource.FORECAST:
        run = forecast.latest(session, unit, day)
        if run is None:
            raise Problem("no_forecast", "there is no forecast of the day")
        run_id = run.id
        lots = [to_lots(value.mwh) for value in run.values]
    elif source is OfferSource.COPY:
        original = next((offer for offer in versions if offer.id == copy_of), None)
        if original is None:
            raise Problem("no_offer", "there is no such version to copy", field="copy_of")
        run_id = original.forecast_run_id
        lots = [hour.lots for hour in original.hours]
    hours = day_hours(day)
    if lots is None or len(lots) != len(hours):
        raise Problem("hours_incomplete", "an offer has one quantity per hour", field="lots")

    low, high = market.rules(session).price_limits(day) or (None, None)
    for older in versions:
        if older.state is OfferState.DRAFT:
            _cancel(session, older, user)
    offer = Offer(
        organization_id=unit.organization_id,
        settlement_unit_id=unit.id,
        day=day,
        version=versions[0].version + 1 if versions else 1,
        state=OfferState.DRAFT,
        source=source,
        forecast_run_id=run_id,
        created_by_id=user.id,
        min_price=low,
        max_price=high,
        hours=[OfferHour(hour=hour, lots=n) for hour, n in zip(hours, lots, strict=True)],
    )
    session.add(offer)
    session.flush()
    _record(session, "create", offer, user, None)
    session.commit()
    return offer


def _open_draft(offer: Offer) -> None:
    if offer.state is not OfferState.DRAFT:
        raise Problem("not_a_draft", "only a draft can change; make a new version")


def change(
    session: Session, offer: Offer, lots: Sequence[int], note: str | None, user: User
) -> Offer:
    """Quantities and note. The price levels are nobody's choice: they are the market's limits,
    or the offer buys nothing in an hour whose price is beyond them (D-091)."""
    _open_draft(offer)
    if len(lots) != len(offer.hours):
        raise Problem("hours_incomplete", "an offer has one quantity per hour", field="lots")
    before = _snapshot(offer)
    for hour, quantity in zip(offer.hours, lots, strict=True):
        hour.lots = quantity
    offer.note = note
    if limits := market.rules(session).price_limits(offer.day):
        offer.min_price, offer.max_price = limits
    session.flush()
    if _snapshot(offer) != before:
        _record(session, "update", offer, user, before)
    session.commit()
    return offer


def compare(session: Session, unit: SettlementUnit, day: date, now: datetime) -> Comparison:
    run = forecast.latest(session, unit, day)
    said = {value.hour: value.mwh for value in run.values} if run else {}
    start = day_start(day) - WEEK
    seen = metering.portfolio(session, unit, start, start + DAY, now).hours["mwh"]
    before: list[float | None] = []
    for hour in day_hours(day):
        value = float(seen.get(pd.Timestamp(hour - WEEK), math.nan))
        before.append(None if math.isnan(value) else value)
    return Comparison(run, [said.get(hour) for hour in day_hours(day)], before)


def has_limits(offer: Offer, rules: market.Rules) -> bool:
    """Whether the price levels are the lowest and highest price of the market on that day."""
    return (offer.min_price, offer.max_price) == rules.price_limits(offer.day)


def _far(offer: Offer, reference: Sequence[float | None], percent: float) -> list[int]:
    """Periods that differ from the reference by more than the percentage and more than a lot."""
    periods: list[int] = []
    for period, (hour, other) in enumerate(zip(offer.hours, reference, strict=True), start=1):
        if other is None:
            continue
        difference = abs(to_mwh(hour.lots) - other)
        if difference > to_mwh(1) and difference > other * percent / 100:
            periods.append(period)
    return periods


def check(
    offer: Offer, against: Comparison, limits: OfferSettings, rules: market.Rules, now: datetime
) -> list[Issue]:
    """What stands against the offer, or should be looked at. Errors come first."""
    issues: list[Issue] = []

    def add(code: str, level: Level, periods: list[int] | None = None) -> None:
        issues.append(Issue(code, level, periods or []))

    if offer.day <= market_day_period(now)[0]:
        add("day_passed", Level.ERROR)
    if offer.min_price is None or offer.max_price is None:
        add("prices_missing", Level.ERROR)
    elif not has_limits(offer, rules):
        add("prices_limits", Level.ERROR)
    if negative := [n for n, hour in enumerate(offer.hours, start=1) if hour.lots < 0]:
        add("negative", Level.ERROR, negative)
    if not any(hour.lots for hour in offer.hours):
        add("empty", Level.WARNING)
    run = against.run
    if run:
        if run.method is not Method.MODEL:
            add("forecast_simple", Level.WARNING)
        if offer.forecast_run_id is not None and offer.forecast_run_id != run.id:
            add("forecast_newer", Level.WARNING)
        if far := _far(offer, against.forecast, limits.warn_forecast_percent):
            add("far_from_forecast", Level.WARNING, far)
    if far := _far(offer, against.last_week, limits.warn_week_percent):
        add("far_from_last_week", Level.WARNING, far)
    return issues


def approve(session: Session, unit: SettlementUnit, offer: Offer, user: User) -> Offer:
    """The draft becomes the version that counts. A person does this, never a job."""
    _open_draft(offer)
    audit.refuse_own(session, "offer", offer.id, user)
    now = utc_now()
    limits = settings_of(session, unit.organization_id)
    against = compare(session, unit, offer.day, now)
    issues = check(offer, against, limits, market.rules(session), now)
    blocking = next((issue for issue in issues if issue.level is Level.ERROR), None)
    if blocking:
        raise Problem(f"offer_{blocking.code}", "the offer has errors")
    former = approved(session, unit, offer.day)
    if former:
        _cancel(session, former, user)
    before = _snapshot(offer)
    offer.state = OfferState.APPROVED
    offer.approved_at, offer.approved_by_id = now, user.id
    session.flush()
    _record(session, "approve", offer, user, before)
    session.commit()
    return offer


def export(
    session: Session, unit: SettlementUnit, offer: Offer, kind: FileKind, user: User
) -> tuple[str, bytes]:
    """Name and content of a file for a market screen. A person uploads it; that it was made is
    written down before it is handed over."""
    if offer.state is not OfferState.APPROVED:
        raise Problem("not_approved", "only the approved version becomes a file")
    ahead = offer.day > market_day_period(utc_now())[0]
    if ahead and not has_limits(offer, market.rules(session)):  # changed since the approval
        raise Problem("offer_prices_limits", "the prices are not the market's limits of the day")
    if kind is FileKind.SCHEDULE:
        if not unit.code:
            raise Problem("unit_code_missing", "the settlement unit has no EIC code")
        if unit.direction is Direction.GENERATION:
            raise Problem("schedule_from_plan", "the schedule of a plant comes from its plan")
        content = files.schedule(offer, unit)
    else:
        content = files.hourly_offer(offer, unit)
    name = files.file_name(kind, offer, unit)
    after = {
        "kind": kind.value,
        "file": name,
        "version": offer.version,
        "sha256": hashlib.sha256(content).hexdigest(),
    }
    audit.record(session, "export", "offer", offer.id, user=user, after=after)
    session.commit()
    return name, content


def exports(session: Session, offer: Offer) -> list[AuditLog]:
    """The files made of a version, newest first; `after` has kind, file, version and sha256."""
    query = (
        select(AuditLog)
        .where(
            AuditLog.organization_id == offer.organization_id,
            AuditLog.object_type == "offer",
            AuditLog.object_id == str(offer.id),
            AuditLog.action == "export",
        )
        .order_by(AuditLog.id.desc())
    )
    return list(session.scalars(query))


@dataclass(frozen=True)
class Position:
    """What a participant traded day-ahead; purchase positive, sale negative."""

    mwh: list[float | None]  # per hour of the day
    from_offers: bool  # approved offers stand in for a matching result
    lacking: list[SettlementUnit]  # units without an approved offer, when offers stand in


def position(
    session: Session, party_id: int, units: Sequence[SettlementUnit], day: date
) -> Position:
    """The matching result; without one, the approved offers of the units, if all have one."""
    hours = day_hours(day)
    r = OfferResult
    query = select(r.hour, r.lots).where(
        r.party_id == party_id, r.current, r.hour >= hours[0], r.hour <= hours[-1]
    )
    results = {hour: lots for hour, lots in session.execute(query)}  # noqa: C416
    if results:
        found = [results.get(hour) for hour in hours]
        mwh = [None if lots is None else to_mwh(lots) for lots in found]
        return Position(mwh, from_offers=False, lacking=[])
    offered = [(unit, approved(session, unit, day)) for unit in units]
    lacking = [unit for unit, offer in offered if offer is None]
    if lacking:
        return Position([None] * len(hours), from_offers=True, lacking=lacking)
    total = [0] * len(hours)
    for unit, offer in offered:
        sign = 1 if unit.direction is Direction.CONSUMPTION else -1
        for i, row in enumerate(offer.hours if offer else []):
            total[i] += sign * row.lots
    return Position([to_mwh(lots) for lots in total], from_offers=True, lacking=[])
