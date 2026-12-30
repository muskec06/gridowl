# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Request and response bodies of the generation endpoints."""

from datetime import date, datetime
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

from gridowl.core.time import to_utc
from gridowl.generation.models import OutageReason, PlanSource, PlanState

Instant = Annotated[AwareDatetime, AfterValidator(to_utc)]


class OutageIn(BaseModel):
    plant_id: int
    start_at: Instant
    end_at: Instant | None = None
    available_mw: float = Field(default=0.0, ge=0)
    reason: OutageReason
    note: str | None = Field(default=None, max_length=500)
    withdrawn: bool = False


class OutageOut(OutageIn):
    model_config = ConfigDict(from_attributes=True)

    id: int


class IncomeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    income: float | None
    mwh: float | None
    mean_ptf: float | None
    hours: int
    stand_ins: bool


class AvailableOut(BaseModel):
    start: datetime
    mw: float


class PlanIn(BaseModel):
    plant_id: int
    day: date
    source: PlanSource
    copy_of: int | None = None  # id of the version

    @model_validator(mode="after")
    def _origin(self) -> Self:
        if (self.copy_of is not None) != (self.source is PlanSource.COPY):
            raise ValueError("copy_of belongs to a copy, and only to that")
        return self


class PlanChange(BaseModel):
    mw: list[Annotated[float, Field(ge=0, le=100_000, allow_inf_nan=False)]]
    note: str | None = Field(default=None, max_length=500)


class PlanHourOut(BaseModel):
    hour: datetime
    mw: float
    available_mw: float


class IssueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    blocking: bool
    periods: list[int]


class ExportOut(BaseModel):
    file: str
    sha256: str
    at: datetime
    by: str | None


class PlanOut(BaseModel):
    id: int
    plant_id: int
    day: date
    version: int
    state: PlanState
    source: PlanSource
    note: str | None
    created_at: datetime
    created_by: str | None
    approved_at: datetime | None
    approved_by: str | None
    total_mwh: float
    hours: list[PlanHourOut]
    issues: list[IssueOut]
    exports: list[ExportOut]  # newest first
