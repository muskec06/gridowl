# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Request and response bodies of the job endpoints."""

from datetime import date, datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, Field

from gridowl.jobs.models import JobRun, RunState


class JobIn(BaseModel):
    schedule: str = Field(max_length=200)
    enabled: bool


class RunIn(BaseModel):
    """Empty: one run for today. With both days: one run per day."""

    first: date | None = None
    last: date | None = None


class RunOut(BaseModel):
    id: int
    job_id: int
    kind: str
    planned_for: datetime | None
    target_day: date
    backfill: bool
    state: RunState
    started_at: datetime | None
    finished_at: datetime | None
    summary: dict[str, int]
    error: str | None

    @classmethod
    def of(cls, run: JobRun) -> Self:
        fields = {name: getattr(run, name) for name in cls.model_fields if name != "kind"}
        return cls(kind=run.job.kind, **fields)


class RunLogOut(BaseModel):
    log: str


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    schedule: str
    enabled: bool
    by_day: bool
    next_run_at: datetime | None
    last_run: RunOut | None
