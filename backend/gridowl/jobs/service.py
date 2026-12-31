# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Planning, queueing and running of jobs."""

import traceback
from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased, sessionmaker

from gridowl.connectors.base import ConnectorError
from gridowl.core import audit
from gridowl.core.errors import Problem
from gridowl.core.models import Organization, User
from gridowl.core.time import market_day_period, utc_now
from gridowl.jobs import schedule
from gridowl.jobs.models import Job, JobRun, RunState
from gridowl.jobs.registry import JobContext, JobKind
from gridowl.settings import Settings

CATCH_UP = timedelta(hours=6)  # after a stop, a missed run this old is still made
MAX_BACKFILL_DAYS = 400
LOG_LINES = 300
MOST_AT_ONCE = 2  # runs of one organization; the scheduler has three workers
WAITS, RUNS = timedelta(minutes=30), timedelta(hours=3)  # longer is not normal


def ensure_jobs(session: Session, kinds: Mapping[str, JobKind], now: datetime) -> None:
    """Every active organization has one job per kind, with the kind's default schedule."""
    known = {(org, kind) for org, kind in session.execute(select(Job.organization_id, Job.kind))}
    active = session.scalars(select(Organization.id).where(Organization.active)).all()
    for organization_id in active:
        for kind in kinds.values():
            if (organization_id, kind.name) not in known:
                session.add(
                    Job(
                        organization_id=organization_id,
                        kind=kind.name,
                        schedule=kind.schedule,
                        parameters=dict(kind.parameters),
                        created_at=now,
                        updated_at=now,
                    )
                )
    session.commit()


def queue_due(session: Session, kinds: Mapping[str, JobKind], now: datetime) -> int:
    """Queue the newest planned time of every enabled job that has not run yet."""
    jobs = session.scalars(
        select(Job)
        .join(Organization, Organization.id == Job.organization_id)
        .where(Job.enabled, Organization.active)
    ).all()
    queued = 0
    for job in jobs:
        planned = schedule.latest(job.schedule, now)
        # a time before the last edit belongs to the old schedule
        if job.kind not in kinds or planned < max(job.updated_at, now - CATCH_UP):
            continue
        done = select(JobRun.id).where(JobRun.job_id == job.id, JobRun.planned_for == planned)
        if session.scalar(done) is not None:
            continue
        day, _ = market_day_period(planned)
        session.add(
            JobRun(
                job_id=job.id,
                planned_for=planned,
                target_day=day,
                state=RunState.QUEUED,
                created_at=now,
            )
        )
        queued += 1
    session.commit()
    return queued


def queue_manual(
    session: Session, job: Job, user: User, days: Sequence[date] | None = None
) -> list[JobRun]:
    """Queue one run for today, or one per day of a backfill."""
    if days is not None and not 0 < len(days) <= MAX_BACKFILL_DAYS:
        raise Problem("range_too_long", "too many days", status=422, field="last")
    today, _ = market_day_period(utc_now())
    runs = [
        JobRun(
            job_id=job.id,
            target_day=day,
            backfill=days is not None,
            state=RunState.QUEUED,
            user_id=user.id,
        )
        for day in (days if days is not None else [today])
    ]
    session.add_all(runs)
    after = {"kind": job.kind, "from": str(runs[0].target_day), "to": str(runs[-1].target_day)}
    audit.record(session, "run", "job", job.id, user=user, after=after)
    session.commit()
    return runs


def failed_kinds(session: Session, organization_id: int, since: datetime) -> list[str]:
    """Kinds of job with a run that failed; repeated past days are watched by who asked."""
    query = (
        select(Job.kind)
        .join(JobRun, JobRun.job_id == Job.id)
        .where(
            Job.organization_id == organization_id,
            JobRun.state == RunState.FAILED,
            JobRun.finished_at >= since,
            ~JobRun.backfill,
        )
        .distinct()
        .order_by(Job.kind)
    )
    return list(session.scalars(query))


def late_kinds(session: Session, organization_id: int, now: datetime) -> list[str]:
    """Kinds of job whose last planned run was not made, waits for long or does not end."""
    found: list[str] = []
    jobs = select(Job).where(Job.organization_id == organization_id, Job.enabled)
    for job in session.scalars(jobs.order_by(Job.kind)):
        planned = schedule.latest(job.schedule, now - WAITS)
        if planned < job.updated_at:
            continue  # belongs to an older schedule
        run = session.scalar(
            select(JobRun).where(JobRun.job_id == job.id, JobRun.planned_for == planned)
        )
        stuck = run and run.state is RunState.RUNNING and (run.started_at or now) < now - RUNS
        if run is None or run.state is RunState.QUEUED or stuck:
            found.append(job.kind)
    return found


def claim(session: Session, now: datetime) -> int | None:
    """Take the next queued run whose job is free. Planned runs go before runs by hand, and the
    organization with the least work in progress goes first; no organization takes every worker,
    so a long backfill of one never holds up another."""
    busy = aliased(JobRun)
    other = aliased(Job)
    working = (
        select(func.count())
        .select_from(busy)
        .join(other, other.id == busy.job_id)
        .where(other.organization_id == Job.organization_id, busy.state == RunState.RUNNING)
        .correlate(Job)
        .scalar_subquery()
    )
    candidate = session.scalar(
        select(JobRun.id)
        .join(Job, Job.id == JobRun.job_id)
        .where(JobRun.state == RunState.QUEUED, working < MOST_AT_ONCE)
        .where(
            ~select(busy.id)
            .where(busy.job_id == JobRun.job_id, busy.state == RunState.RUNNING)
            .exists()
        )
        .order_by(JobRun.planned_for.is_(None), working, JobRun.id)
        .limit(1)
    )
    if candidate is None:
        return None
    taken = (
        update(JobRun)
        .where(JobRun.id == candidate, JobRun.state == RunState.QUEUED)
        .values(state=RunState.RUNNING, started_at=now)
        .returning(JobRun.id)
    )
    try:
        claimed = session.scalar(taken)
        session.commit()
    except IntegrityError:  # another run of the job started in between
        session.rollback()
        return None
    return claimed


def execute(
    factory: sessionmaker[Session],
    kinds: Mapping[str, JobKind],
    settings: Settings,
    run_id: int,
    now: datetime,
) -> None:
    """Run a claimed run to its end. Whatever happens, the row gets a final state."""
    with factory() as session:
        run = session.get_one(JobRun, run_id)
        context = JobContext(
            session=session,
            settings=settings,
            organization_id=run.job.organization_id,
            day=run.target_day,
            now=now,
            backfill=run.backfill,
            parameters=dict(run.job.parameters),
            user=session.get(User, run.user_id) if run.user_id else None,
        )
        summary: dict[str, int] = {}
        try:
            summary = kinds[run.job.kind].function(context)
        except (ConnectorError, Problem) as error:
            context.fail(error.code, str(error))
        except Exception:  # a job must never stop the scheduler
            context.fail("internal", traceback.format_exc())
    # a fresh session: the job's own may be broken
    with factory() as session:
        run = session.get_one(JobRun, run_id)
        run.state = RunState.FAILED if context.error else RunState.OK
        run.error = context.error
        run.summary = summary
        run.log = "\n".join(context.lines[-LOG_LINES:])
        run.finished_at = utc_now()
        session.commit()


def close_interrupted(session: Session) -> None:
    """At start nothing can be running: such rows were left by a stopped process."""
    session.execute(
        update(JobRun)
        .where(JobRun.state == RunState.RUNNING)
        .values(state=RunState.FAILED, error="interrupted", finished_at=utc_now())
    )
    session.commit()
