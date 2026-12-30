# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Forecast endpoints."""

from datetime import date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, ConfigDict, Field

from gridowl.core import records
from gridowl.core.auth import CurrentUser, OperatorUser
from gridowl.core.db import SessionDep
from gridowl.forecast import calendar, training
from gridowl.forecast.models import DayType, ForecastModel

router = APIRouter(tags=["forecast"])


class HolidayIn(BaseModel):
    type: DayType
    name: str | None = Field(default=None, max_length=100)


class SpecialDayOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    day: date
    type: DayType
    code: str | None
    name: str | None
    changed: bool


class YearOut(BaseModel):
    complete: bool  # the built-in calendar has this year's religious holidays
    days: list[SpecialDayOut]


@router.get("/holidays")
def holidays(
    year: Annotated[int, Query(ge=2000, le=2100)], user: CurrentUser, session: SessionDep
) -> YearOut:
    rows = calendar.special_days(
        session, user.organization_id, date(year, 1, 1), date(year, 12, 31)
    )
    return YearOut(
        complete=calendar.FIRST_YEAR <= year <= calendar.LAST_YEAR,
        days=[SpecialDayOut.model_validate(row) for row in rows],
    )


@router.put("/holidays/{day}", status_code=status.HTTP_204_NO_CONTENT)
def change_holiday(day: date, data: HolidayIn, user: OperatorUser, session: SessionDep) -> None:
    calendar.change_day(session, day, data.type, (data.name or "").strip() or None, user)


@router.delete("/holidays/{day}", status_code=status.HTTP_204_NO_CONTENT)
def restore_holiday(day: date, user: OperatorUser, session: SessionDep) -> None:
    calendar.restore_day(session, day, user)


class ModelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    settlement_unit_id: int
    version: int
    trained_at: datetime
    first_day: date
    last_day: date
    metrics: dict[str, Any]
    active: bool


@router.get("/forecast/models")
def models(user: CurrentUser, session: SessionDep) -> list[ModelOut]:
    """Trained models, newest first."""
    rows = records.list_own(session, ForecastModel, user)
    return [ModelOut.model_validate(row) for row in reversed(rows)]


@router.post("/forecast/models/{model_id}/activate")
def activate_model(model_id: int, user: OperatorUser, session: SessionDep) -> ModelOut:
    return ModelOut.model_validate(training.activate(session, model_id, user))
