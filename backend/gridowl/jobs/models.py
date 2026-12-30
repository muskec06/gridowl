# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Scheduled work and its history."""

from datetime import date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, ForeignKey, Index, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from gridowl.core.db import Base, UtcDateTime, str_enum
from gridowl.core.records import OwnedRecord
from gridowl.core.time import utc_now


class RunState(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    OK = "ok"
    FAILED = "failed"


class Job(OwnedRecord):
    """One kind of work of one organization. The kinds are registered in job_kinds.py."""

    __tablename__ = "job"
    __table_args__ = (UniqueConstraint("organization_id", "kind"),)

    kind: Mapped[str] = mapped_column(String(64))
    schedule: Mapped[str] = mapped_column(String(200))  # see jobs/schedule.py
    enabled: Mapped[bool] = mapped_column(default=True)
    parameters: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class JobRun(Base):
    __tablename__ = "job_run"
    __table_args__ = (
        # a planned time runs once, and a job never runs twice at the same time
        UniqueConstraint("job_id", "planned_for"),
        Index(
            "ix_job_run_running",
            "job_id",
            unique=True,
            sqlite_where=text("state = 'running'"),
            postgresql_where=text("state = 'running'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("job.id"), index=True)
    planned_for: Mapped[datetime | None] = mapped_column(UtcDateTime)  # None: started by hand
    target_day: Mapped[date]  # market day the work is about
    backfill: Mapped[bool] = mapped_column(default=False)
    state: Mapped[RunState] = mapped_column(str_enum(RunState), index=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)
    started_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    finished_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    summary: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)  # counts by name
    error: Mapped[str | None] = mapped_column(String(64))  # code, explained by the interface
    log: Mapped[str] = mapped_column(Text, default="")
    user_id: Mapped[int | None] = mapped_column(ForeignKey("user_account.id"))

    job: Mapped[Job] = relationship(lazy="joined")
