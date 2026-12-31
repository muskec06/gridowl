# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Offer endpoints."""

from datetime import date, datetime
from typing import Annotated, Self

from fastapi import APIRouter, Response, status
from pydantic import BaseModel, ConfigDict, Field, model_validator

from gridowl.core import audit, records
from gridowl.core.auth import CurrentUser, OperatorUser
from gridowl.core.db import SessionDep
from gridowl.core.models import User
from gridowl.core.time import utc_now
from gridowl.forecast import service as forecast
from gridowl.market import service as market
from gridowl.metering.models import SettlementUnit
from gridowl.offers import service, today
from gridowl.offers.files import MEDIA_TYPES, FileKind
from gridowl.offers.first_steps import FirstStep, first_steps
from gridowl.offers.lots import to_lots, to_mwh
from gridowl.offers.models import Offer, OfferSource, OfferState

router = APIRouter(tags=["offers"])

Lots = Annotated[int, Field(ge=0, le=100_000)]
Percent = Annotated[float, Field(gt=0, le=1000, allow_inf_nan=False)]


class SettingsBody(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    warn_forecast_percent: Percent
    warn_week_percent: Percent


@router.get("/offer-settings")
def offer_settings(user: CurrentUser, session: SessionDep) -> SettingsBody:
    row = service.settings_of(session, user.organization_id)
    session.commit()
    return SettingsBody.model_validate(row)


@router.put("/offer-settings")
def change_offer_settings(
    data: SettingsBody, user: OperatorUser, session: SessionDep
) -> SettingsBody:
    row = service.settings_of(session, user.organization_id)
    before = records.snapshot(row)
    for name, value in data.model_dump().items():
        setattr(row, name, value)
    session.flush()
    audit.record(
        session,
        "update",
        "offer_settings",
        row.id,
        user=user,
        before=before,
        after=records.snapshot(row),
    )
    session.commit()
    return SettingsBody.model_validate(row)


class OfferIn(BaseModel):
    settlement_unit_id: int
    day: date
    source: OfferSource
    lots: list[Lots] | None = None
    copy_of: int | None = None  # id of the version

    @model_validator(mode="after")
    def _origin(self) -> Self:
        if (self.lots is not None) != (self.source is OfferSource.MANUAL):
            raise ValueError("lots belong to an offer made by hand, and only to that")
        if (self.copy_of is not None) != (self.source is OfferSource.COPY):
            raise ValueError("copy_of belongs to a copy, and only to that")
        return self


class OfferChange(BaseModel):
    lots: list[Lots]
    note: str | None = Field(default=None, max_length=500)


class HourOut(BaseModel):
    hour: datetime
    lots: int
    mwh: float
    forecast_mwh: float | None
    last_week_mwh: float | None


class IssueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    level: service.Level
    periods: list[int]


class ExportOut(BaseModel):
    kind: FileKind
    file: str
    sha256: str
    at: datetime
    by: str | None


class OfferOut(BaseModel):
    id: int
    settlement_unit_id: int
    day: date
    version: int
    state: OfferState
    source: OfferSource
    min_price: float | None
    max_price: float | None
    prices_current: bool  # the market's limits of the day
    note: str | None
    created_at: datetime
    created_by: str | None
    approved_at: datetime | None
    approved_by: str | None
    total_lots: int
    total_mwh: float
    rounding_mwh: float | None  # what rounding to lots adds to the forecast it was made from
    hours: list[HourOut]
    issues: list[IssueOut]
    exports: list[ExportOut]  # newest first


def _name(session: SessionDep, user_id: int | None) -> str | None:
    user = session.get(User, user_id) if user_id else None
    return user.name if user else None


def _out(session: SessionDep, offer: Offer, against: service.Comparison, user: User) -> OfferOut:
    now = utc_now()
    limits = service.settings_of(session, user.organization_id)
    rules = market.rules(session)
    total = to_mwh(sum(hour.lots for hour in offer.hours))
    run = against.run
    same = run is not None and run.id == offer.forecast_run_id
    said = [value for value in against.forecast if value is not None]
    rounding = to_mwh(sum(to_lots(value) for value in said)) - sum(said)
    # an old version is history: nothing is to be done about it
    issues = (
        service.check(offer, against, limits, rules, now) if offer.state is OfferState.DRAFT else []
    )
    return OfferOut(
        id=offer.id,
        settlement_unit_id=offer.settlement_unit_id,
        day=offer.day,
        version=offer.version,
        state=offer.state,
        source=offer.source,
        min_price=offer.min_price,
        max_price=offer.max_price,
        prices_current=service.has_limits(offer, rules),
        note=offer.note,
        created_at=offer.created_at,
        created_by=_name(session, offer.created_by_id),
        approved_at=offer.approved_at,
        approved_by=_name(session, offer.approved_by_id),
        total_lots=sum(hour.lots for hour in offer.hours),
        total_mwh=total,
        rounding_mwh=rounding if same else None,
        hours=[
            HourOut(
                hour=hour.hour,
                lots=hour.lots,
                mwh=to_mwh(hour.lots),
                forecast_mwh=predicted,
                last_week_mwh=before,
            )
            for hour, predicted, before in zip(
                offer.hours, against.forecast, against.last_week, strict=True
            )
        ],
        issues=[IssueOut.model_validate(issue) for issue in issues],
        exports=[
            ExportOut.model_validate(
                (row.after or {}) | {"at": row.at, "by": _name(session, row.user_id)}
            )
            for row in service.exports(session, offer)
        ],
    )


def _one(session: SessionDep, offer: Offer, user: User) -> OfferOut:
    unit = records.get_own(session, SettlementUnit, offer.settlement_unit_id, user)
    return _out(session, offer, service.compare(session, unit, offer.day, utc_now()), user)


@router.get("/offers")
def offers(
    settlement_unit_id: int, day: date, user: CurrentUser, session: SessionDep
) -> list[OfferOut]:
    """Every version of a day's offer, newest first."""
    unit = records.get_own(session, SettlementUnit, settlement_unit_id, user)
    against = service.compare(session, unit, day, utc_now())
    return [_out(session, row, against, user) for row in service.offers_of(session, unit, day)]


class NearestOut(BaseModel):
    day: date | None


@router.get("/offers/nearest")
def nearest_offer(
    settlement_unit_id: int, day: date, user: CurrentUser, session: SessionDep
) -> NearestOut:
    """The closest other day with an offer, for a day that has none."""
    unit = records.get_own(session, SettlementUnit, settlement_unit_id, user)
    return NearestOut(day=service.nearest_day(session, unit, day))


@router.post("/offers", status_code=status.HTTP_201_CREATED)
def create_offer(data: OfferIn, user: OperatorUser, session: SessionDep) -> OfferOut:
    """A new draft from the newest forecast, by hand, or as a copy of the last version."""
    unit = records.get_own(session, SettlementUnit, data.settlement_unit_id, user)
    return _one(
        session,
        service.create(session, unit, data.day, data.source, user, data.lots, data.copy_of),
        user,
    )


@router.put("/offers/{offer_id}")
def change_offer(
    offer_id: int, data: OfferChange, user: OperatorUser, session: SessionDep
) -> OfferOut:
    offer = records.get_own(session, Offer, offer_id, user)
    note = (data.note or "").strip() or None
    service.change(session, offer, data.lots, note, user)
    return _one(session, offer, user)


@router.post("/offers/{offer_id}/approve")
def approve_offer(offer_id: int, user: OperatorUser, session: SessionDep) -> OfferOut:
    offer = records.get_own(session, Offer, offer_id, user)
    unit = records.get_own(session, SettlementUnit, offer.settlement_unit_id, user)
    return _one(session, service.approve(session, unit, offer, user), user)


@router.post("/offers/{offer_id}/files/{kind}")
def export_offer(
    offer_id: int, kind: FileKind, user: OperatorUser, session: SessionDep
) -> Response:
    """The approved offer as a file for a market screen. POST, because it is written down."""
    offer = records.get_own(session, Offer, offer_id, user)
    unit = records.get_own(session, SettlementUnit, offer.settlement_unit_id, user)
    name, content = service.export(session, unit, offer, kind, user)
    headers = {"Content-Disposition": f'attachment; filename="{name}"'}
    return Response(content, media_type=MEDIA_TYPES[kind], headers=headers)


class StepOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    step: today.Step
    done: bool
    at: datetime | None
    due_at: datetime
    lacking_hours: int
    simple: bool


class UnitDayOut(BaseModel):
    settlement_unit_id: int
    name: str
    plant_id: int | None  # for a generation unit: the plant whose plan comes next
    steps: list[StepOut]


@router.get("/today")
def day_steps(day: date, user: CurrentUser, session: SessionDep) -> list[UnitDayOut]:
    """The daily loop of a delivery day for every consumption unit, and for the plants that notify a
    schedule."""
    now = utc_now()
    deadlines = today.deadlines_of(session, user.organization_id)
    units = [
        UnitDayOut(
            settlement_unit_id=unit.id,
            name=unit.name,
            plant_id=None,
            steps=[
                StepOut.model_validate(step)
                for step in today.steps(session, unit, day, deadlines, now)
            ],
        )
        for unit in forecast.units(session, user.organization_id)
    ]
    plants = [
        UnitDayOut(
            settlement_unit_id=found.unit.id,
            name=found.unit.name,
            plant_id=found.plant_id,
            steps=[StepOut.model_validate(step)],
        )
        for found, step in today.plant_steps(session, user.organization_id, day, deadlines)
    ]
    return units + plants


@router.get("/deadlines")
def deadlines(user: CurrentUser, session: SessionDep) -> today.Deadlines:
    return today.deadlines_of(session, user.organization_id)


@router.put("/deadlines")
def change_deadlines(
    data: today.Deadlines, user: OperatorUser, session: SessionDep
) -> today.Deadlines:
    return today.set_deadlines(session, data, user)


class FirstStepOut(BaseModel):
    step: FirstStep
    done: bool


@router.get("/first-steps")
def missing(user: CurrentUser, session: SessionDep) -> list[FirstStepOut]:
    """From an empty organization to the first approved offer."""
    found = first_steps(session, user.organization_id)
    return [FirstStepOut(step=step, done=done) for step, done in found.items()]
