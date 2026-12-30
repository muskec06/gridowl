# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Offer endpoints."""

from datetime import date, datetime
from typing import Annotated, Self

from fastapi import APIRouter, status
from pydantic import BaseModel, ConfigDict, Field, model_validator

from gridowl.core import audit, records
from gridowl.core.auth import CurrentUser, OperatorUser
from gridowl.core.db import SessionDep
from gridowl.core.models import User
from gridowl.core.time import utc_now
from gridowl.metering.models import SettlementUnit
from gridowl.offers import service
from gridowl.offers.lots import to_mwh
from gridowl.offers.models import Offer, OfferSource, OfferState

router = APIRouter(tags=["offers"])

Lots = Annotated[int, Field(ge=0, le=100_000)]
Price = Annotated[float, Field(ge=0, le=1_000_000, allow_inf_nan=False)]
Percent = Annotated[float, Field(gt=0, le=1000, allow_inf_nan=False)]


class SettingsBody(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    min_price: Price | None
    max_price: Price | None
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

    @model_validator(mode="after")
    def _lots_only_by_hand(self) -> Self:
        if (self.lots is not None) != (self.source is OfferSource.MANUAL):
            raise ValueError("lots belong to an offer made by hand, and only to that")
        return self


class OfferChange(BaseModel):
    lots: list[Lots]
    min_price: Price | None
    max_price: Price | None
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


class OfferOut(BaseModel):
    id: int
    settlement_unit_id: int
    day: date
    version: int
    state: OfferState
    source: OfferSource
    min_price: float | None
    max_price: float | None
    note: str | None
    created_at: datetime
    approved_at: datetime | None
    approved_by: str | None
    total_lots: int
    total_mwh: float
    rounding_mwh: float | None  # the offer minus the forecast it was made from
    hours: list[HourOut]
    issues: list[IssueOut]


def _out(session: SessionDep, offer: Offer, against: service.Comparison, user: User) -> OfferOut:
    now = utc_now()
    limits = service.settings_of(session, user.organization_id)
    total = to_mwh(sum(hour.lots for hour in offer.hours))
    run = against.run
    same = run is not None and run.id == offer.forecast_run_id
    said = sum(value for value in against.forecast if value is not None)
    approver = session.get(User, offer.approved_by_id) if offer.approved_by_id else None
    # an old version is history: nothing is to be done about it
    issues = service.check(offer, against, limits, now) if offer.state is OfferState.DRAFT else []
    return OfferOut(
        id=offer.id,
        settlement_unit_id=offer.settlement_unit_id,
        day=offer.day,
        version=offer.version,
        state=offer.state,
        source=offer.source,
        min_price=offer.min_price,
        max_price=offer.max_price,
        note=offer.note,
        created_at=offer.created_at,
        approved_at=offer.approved_at,
        approved_by=approver.name if approver else None,
        total_lots=sum(hour.lots for hour in offer.hours),
        total_mwh=total,
        rounding_mwh=total - said if same else None,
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


@router.post("/offers", status_code=status.HTTP_201_CREATED)
def create_offer(data: OfferIn, user: OperatorUser, session: SessionDep) -> OfferOut:
    """A new draft from the newest forecast, by hand, or as a copy of the last version."""
    unit = records.get_own(session, SettlementUnit, data.settlement_unit_id, user)
    return _one(
        session, service.create(session, unit, data.day, data.source, user, data.lots), user
    )


@router.put("/offers/{offer_id}")
def change_offer(
    offer_id: int, data: OfferChange, user: OperatorUser, session: SessionDep
) -> OfferOut:
    offer = records.get_own(session, Offer, offer_id, user)
    note = (data.note or "").strip() or None
    service.change(session, offer, data.lots, data.min_price, data.max_price, note, user)
    return _one(session, offer, user)


@router.post("/offers/{offer_id}/approve")
def approve_offer(offer_id: int, user: OperatorUser, session: SessionDep) -> OfferOut:
    offer = records.get_own(session, Offer, offer_id, user)
    unit = records.get_own(session, SettlementUnit, offer.settlement_unit_id, user)
    return _one(session, service.approve(session, unit, offer, user), user)
