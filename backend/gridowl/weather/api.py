# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Weather endpoints."""

from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from gridowl.core import records
from gridowl.core.auth import CurrentUser
from gridowl.core.db import SessionDep
from gridowl.metering.models import Site
from gridowl.weather import service

router = APIRouter(prefix="/weather", tags=["weather"])


class SiteWeatherOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    site_id: int
    forecast_at: datetime | None
    actual_until: datetime | None


@router.get("/status")
def weather_status(user: CurrentUser, session: SessionDep) -> list[SiteWeatherOut]:
    """How fresh the weather of every site is."""
    sites = records.list_own(session, Site, user)
    return [SiteWeatherOut.model_validate(row) for row in service.status(session, sites)]
