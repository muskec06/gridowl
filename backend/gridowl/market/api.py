# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Published prices, which everyone who is signed in reads, and the regulator's numbers."""

from datetime import date

from fastapi import APIRouter, status

from gridowl.core.auth import CurrentUser, HostUser
from gridowl.core.db import SessionDep
from gridowl.core.time import market_day_period, utc_now
from gridowl.market import parameters, service
from gridowl.market.schemas import MarketDayOut, ParameterIn, ParameterOut

router = APIRouter(tags=["market"])


@router.get("/market")
def market_day(day: date, user: CurrentUser, session: SessionDep) -> MarketDayOut:
    """Every hour of a delivery day, and the means of its month."""
    return MarketDayOut.model_validate(service.market_day(session, day))


@router.get("/market-parameters")
def market_parameters(_user: HostUser, session: SessionDep) -> list[ParameterOut]:
    """Every number with the day from which it holds, newest first."""
    rules = parameters.rules(session)
    today = market_day_period(utc_now())[0]
    latest = {row.kind: row for row in rules.rows if row.valid_from <= today}
    return [
        ParameterOut(
            id=row.id,
            kind=row.kind,
            valid_from=row.valid_from,
            value=row.value,
            source=row.source,
            in_force=latest.get(row.kind) is row,
            upcoming=row.valid_from > today,
            removable=row.id is not None and not parameters.is_past(row.valid_from),
        )
        for row in reversed(rules.rows)
    ]


@router.post("/market-parameters", status_code=status.HTTP_204_NO_CONTENT)
def add_market_parameter(data: ParameterIn, user: HostUser, session: SessionDep) -> None:
    parameters.add(session, data.kind, data.valid_from, data.value, data.source, user)


@router.delete("/market-parameters/{parameter_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_market_parameter(parameter_id: int, user: HostUser, session: SessionDep) -> None:
    parameters.remove(session, parameter_id, user)
