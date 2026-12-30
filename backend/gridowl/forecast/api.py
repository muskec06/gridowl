# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Forecast endpoints."""

from datetime import date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field

from gridowl.core import records
from gridowl.core.auth import CurrentUser, OperatorUser
from gridowl.core.db import SessionDep
from gridowl.core.errors import Problem
from gridowl.core.time import utc_now
from gridowl.forecast import accuracy, calendar, service, training
from gridowl.forecast.models import DayType, ForecastModel, ForecastRun, Method
from gridowl.metering.models import SettlementUnit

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


class IssueIn(BaseModel):
    settlement_unit_id: int
    day: date


class HourOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    hour: datetime
    mwh: float
    uncorrected_mwh: float


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    settlement_unit_id: int
    day: date
    issued_at: datetime
    method: Method
    reason: str | None
    model_version: int | None
    input_hash: str
    known_until: datetime
    filled_share: float
    correction: float
    values: list[HourOut]


def _run(run: ForecastRun) -> RunOut:
    fields = {name: getattr(run, name) for name in RunOut.model_fields if name != "model_version"}
    return RunOut.model_validate(fields | {"model_version": run.model and run.model.version})


@router.get("/forecast/runs")
def forecast_runs(
    settlement_unit_id: int, day: date, user: CurrentUser, session: SessionDep
) -> list[RunOut]:
    """Every forecast of a delivery day, newest first."""
    unit = records.get_own(session, SettlementUnit, settlement_unit_id, user)
    return [_run(run) for run in service.runs_of(session, unit, day)]


@router.post("/forecast/runs", status_code=status.HTTP_201_CREATED)
def issue_forecast(
    data: IssueIn, user: OperatorUser, session: SessionDep, request: Request
) -> RunOut:
    """Forecast a coming day again, with what is known now."""
    unit = records.get_own(session, SettlementUnit, data.settlement_unit_id, user)
    now = utc_now()
    if data.day not in service.delivery_days(now):
        raise Problem("day_not_ahead", "only the next three days are forecast", field="day")
    if unit not in service.units(session, user.organization_id):
        raise Problem("not_consumption", "not a consumption unit", field="settlement_unit_id")
    [run] = service.issue(session, unit, now, [data.day], request.app.state.settings, user)
    session.commit()
    return _run(run)


class DayHourOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    hour: datetime
    actual_mwh: float | None
    provisional: bool
    temperature: float | None


class DayOut(BaseModel):
    can_issue: bool
    issues: int
    run: RunOut | None  # the newest
    hours: list[DayHourOut]


@router.get("/forecast/days/{day}")
def forecast_day(
    day: date, settlement_unit_id: int, user: CurrentUser, session: SessionDep
) -> DayOut:
    """The newest forecast of a day beside what was measured and the temperature."""
    unit = records.get_own(session, SettlementUnit, settlement_unit_id, user)
    now = utc_now()
    runs = service.runs_of(session, unit, day)
    hours = accuracy.day_hours_of(session, unit, day, now)
    return DayOut(
        can_issue=day in service.delivery_days(now),
        issues=len(runs),
        run=_run(runs[0]) if runs else None,
        hours=[DayHourOut.model_validate(hour) for hour in hours],
    )


class DayErrorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    day: date
    forecast_mwh: float
    actual_mwh: float | None
    mape: float | None


class AccuracyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    mape: float | None
    bias: float | None
    days: list[DayErrorOut]
    by_hour: list[float | None]


@router.get("/forecast/accuracy")
def forecast_accuracy(
    settlement_unit_id: int,
    user: CurrentUser,
    session: SessionDep,
    days: Annotated[int, Query(ge=1, le=400)] = 30,
) -> AccuracyOut:
    """Errors of the forecasts of the last days."""
    unit = records.get_own(session, SettlementUnit, settlement_unit_id, user)
    return AccuracyOut.model_validate(accuracy.accuracy(session, unit, days, utc_now()))


class BacktestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    first_day: date
    last_day: date
    horizon: int
    results: dict[str, Any]


@router.get("/forecast/backtests")
def forecast_backtests(
    settlement_unit_id: int, user: CurrentUser, session: SessionDep
) -> list[BacktestOut]:
    unit = records.get_own(session, SettlementUnit, settlement_unit_id, user)
    return [BacktestOut.model_validate(row) for row in accuracy.backtests(session, unit)]
