# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Published prices; everyone who is signed in reads them."""

from datetime import date

from fastapi import APIRouter

from gridowl.core.auth import CurrentUser
from gridowl.core.db import SessionDep
from gridowl.market import service
from gridowl.market.schemas import MarketDayOut

router = APIRouter(tags=["market"])


@router.get("/market")
def market_day(day: date, user: CurrentUser, session: SessionDep) -> MarketDayOut:
    """Every hour of a delivery day, and the means of its month."""
    return MarketDayOut.model_validate(service.market_day(session, day))
