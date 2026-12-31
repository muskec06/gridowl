# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""What a new organization still lacks for its first offer."""

from enum import StrEnum

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from gridowl.forecast.models import ForecastRun
from gridowl.metering.models import Meter, MeterReading, Party, SettlementUnit, Site
from gridowl.offers.models import Offer, OfferSettings, OfferState


class FirstStep(StrEnum):
    """In the order in which they are done."""

    PARTY = "party"
    UNIT = "unit"
    SITE = "site"
    METER = "meter"
    READINGS = "readings"
    LIMITS = "limits"
    FORECAST = "forecast"
    OFFER = "offer"


def first_steps(session: Session, organization_id: int) -> dict[FirstStep, bool]:
    def there(query: Select[int]) -> bool:
        return session.scalar(query.limit(1)) is not None

    own = organization_id
    meters = select(Meter.id).where(Meter.organization_id == own, Meter.active)
    return {
        FirstStep.PARTY: there(select(Party.id).where(Party.organization_id == own)),
        FirstStep.UNIT: there(
            select(SettlementUnit.id).where(SettlementUnit.organization_id == own)
        ),
        FirstStep.SITE: there(select(Site.id).where(Site.organization_id == own)),
        # a meter without a unit is in no forecast and in no offer
        FirstStep.METER: there(meters.where(Meter.settlement_unit_id.is_not(None))),
        FirstStep.READINGS: there(select(MeterReading.id).where(MeterReading.meter_id.in_(meters))),
        FirstStep.LIMITS: there(
            select(OfferSettings.id).where(
                OfferSettings.organization_id == own,
                OfferSettings.min_price.is_not(None),
                OfferSettings.max_price.is_not(None),
            )
        ),
        FirstStep.FORECAST: there(select(ForecastRun.id).where(ForecastRun.organization_id == own)),
        FirstStep.OFFER: there(
            select(Offer.id).where(Offer.organization_id == own, Offer.state == OfferState.APPROVED)
        ),
    }
