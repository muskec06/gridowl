# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Job endpoints: everyone sees the runs, operators start and schedule them."""

from collections.abc import Mapping
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gridowl.core import records
from gridowl.core.auth import CurrentUser, OperatorUser
from gridowl.core.db import SessionDep
from gridowl.core.errors import Problem, not_found
from gridowl.core.models import User
from gridowl.core.time import utc_now
from gridowl.jobs import schedule, schemas, service
from gridowl.jobs.models import Job, JobRun
from gridowl.jobs.registry import JobKind
from gridowl.jobs.scheduler import Scheduler

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _wake(request: Request) -> None:
    scheduler: Scheduler | None = request.app.state.scheduler
    if scheduler:
        scheduler.wake()


def _out(session: Session, jobs: list[Job], kinds: Mapping[str, JobKind]) -> list[schemas.JobOut]:
    newest = (
        select(func.max(JobRun.id))
        .where(JobRun.job_id.in_([job.id for job in jobs]))
        .group_by(JobRun.job_id)
    )
    last = {r.job_id: r for r in session.scalars(select(JobRun).where(JobRun.id.in_(newest)))}
    return [
        schemas.JobOut(
            id=job.id,
            kind=job.kind,
            schedule=job.schedule,
            enabled=job.enabled,
            by_day=job.kind in kinds and kinds[job.kind].by_day,
            next_run_at=schedule.following(job.schedule, utc_now()) if job.enabled else None,
            last_run=schemas.RunOut.of(last[job.id]) if job.id in last else None,
        )
        for job in jobs
    ]


@router.get("")
def jobs(user: CurrentUser, session: SessionDep, request: Request) -> list[schemas.JobOut]:
    return _out(session, records.list_own(session, Job, user), request.app.state.job_kinds)


@router.put("/{row_id}")
def update_job(
    row_id: int, data: schemas.JobIn, user: OperatorUser, session: SessionDep, request: Request
) -> schemas.JobOut:
    schedule.parse(data.schedule)
    job = records.update(session, Job, row_id, data, user)
    return _out(session, [job], request.app.state.job_kinds)[0]


@router.post("/{row_id}/run", status_code=status.HTTP_202_ACCEPTED)
def run_job(
    row_id: int, data: schemas.RunIn, user: OperatorUser, session: SessionDep, request: Request
) -> list[schemas.RunOut]:
    job = records.get_own(session, Job, row_id, user)
    days = None
    if data.first and data.last:
        kind: JobKind | None = request.app.state.job_kinds.get(job.kind)
        if kind is None or not kind.by_day:
            raise Problem("no_backfill", "this job does not work by day", status=422)
        if data.last < data.first:
            raise Problem("invalid_period", "ends before it starts", status=422, field="last")
        count = min((data.last - data.first).days + 1, service.MAX_BACKFILL_DAYS + 1)
        days = [data.first + timedelta(days=i) for i in range(count)]
    runs = service.queue_manual(session, job, user, days)
    _wake(request)
    return [schemas.RunOut.of(run) for run in runs]


def _own_run(session: Session, run_id: int, user: User) -> JobRun:
    run = session.get(JobRun, run_id)
    if run is None or run.job.organization_id != user.organization_id:
        raise not_found()
    return run


@router.get("/runs")
def runs(
    user: CurrentUser,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
) -> list[schemas.RunOut]:
    rows = session.scalars(
        select(JobRun)
        .join(Job)
        .where(Job.organization_id == user.organization_id)
        .order_by(JobRun.id.desc())
        .limit(limit)
    )
    return [schemas.RunOut.of(run) for run in rows]


@router.get("/runs/{run_id}/log")
def run_log(run_id: int, user: CurrentUser, session: SessionDep) -> schemas.RunLogOut:
    return schemas.RunLogOut(log=_own_run(session, run_id, user).log)
