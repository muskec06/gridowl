# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
import threading
import time
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from gridowl.conftest import SignIn, SimClock
from gridowl.connectors.base import ConnectorError
from gridowl.core.errors import Problem
from gridowl.core.models import Organization, OrganizationKind, Role, User
from gridowl.job_kinds import JOB_KINDS
from gridowl.jobs import schedule, service
from gridowl.jobs.models import Job, JobRun, RunState
from gridowl.jobs.registry import JobContext, JobFunction, JobKind
from gridowl.jobs.scheduler import Scheduler
from gridowl.settings import Settings
from sim.demo.seed import seed_master_data

NOW = datetime(2026, 4, 10, 6, 25, tzinfo=UTC)  # 09:25 local


def test_schedules() -> None:
    assert schedule.latest("06:30, 9:15", NOW) == datetime(2026, 4, 10, 6, 15, tzinfo=UTC)
    assert schedule.following("06:30, 9:15", NOW) == datetime(2026, 4, 11, 3, 30, tzinfo=UTC)
    assert schedule.latest("*:40", NOW) == datetime(2026, 4, 10, 5, 40, tzinfo=UTC)
    assert schedule.following("09:25", NOW) == NOW + timedelta(days=1)


@pytest.mark.parametrize("text", ["", "9", "24:00", "09:60", "*:*", "09:00;10:00"])
def test_bad_schedules(text: str) -> None:
    with pytest.raises(Problem, match="list of times"):
        schedule.parse(text)


@pytest.fixture
def factory(app: FastAPI) -> sessionmaker[Session]:
    return app.state.session_factory


def _kinds(function: JobFunction) -> dict[str, JobKind]:
    return {"work": JobKind("work", function, schedule="09:15", parameters={"n": 7})}


def _ok(context: JobContext) -> dict[str, int]:
    context.log(f"day {context.day}")
    return {"n": context.parameters["n"]}


def _runs(session: Session) -> list[JobRun]:
    session.expire_all()
    return list(session.scalars(select(JobRun).order_by(JobRun.id)))


@pytest.fixture
def ready(session: Session, organization: Organization) -> Job:
    """A job that exists since yesterday."""
    service.ensure_jobs(session, _kinds(_ok), NOW - timedelta(days=1))
    return session.scalars(select(Job)).one()


def test_a_planned_time_runs_once(
    session: Session, ready: Job, factory: sessionmaker[Session], settings: Settings
) -> None:
    kinds = _kinds(_ok)
    assert service.queue_due(session, kinds, NOW) == 1
    assert service.queue_due(session, kinds, NOW) == 0
    run_id = service.claim(session, NOW)
    assert run_id is not None
    assert service.claim(session, NOW) is None
    service.execute(factory, kinds, settings, run_id, NOW)
    [run] = _runs(session)
    assert (run.state, run.summary, run.target_day) == (RunState.OK, {"n": 7}, date(2026, 4, 10))
    assert run.log.endswith("day 2026-04-10")
    assert service.queue_due(session, kinds, NOW + timedelta(days=1)) == 1


@pytest.mark.parametrize("change", ["new", "disabled", "late", "inactive"])
def test_when_nothing_is_due(session: Session, organization: Organization, change: str) -> None:
    created = NOW if change == "new" else NOW - timedelta(days=1)
    service.ensure_jobs(session, _kinds(_ok), created)
    if change == "disabled":
        session.scalars(select(Job)).one().enabled = False
    organization.active = change != "inactive"
    session.commit()
    now = NOW + timedelta(hours=7) if change == "late" else NOW
    assert service.queue_due(session, _kinds(_ok), now) == 0


def _raise(error: Exception) -> JobFunction:
    def function(context: JobContext) -> dict[str, int]:
        raise error

    return function


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (ConnectorError("connector_login"), "connector_login"),
        (Problem("no_connection", "x"), "no_connection"),
        (RuntimeError("boom"), "internal"),
    ],
)
def test_failures_are_recorded(
    session: Session,
    ready: Job,
    factory: sessionmaker[Session],
    settings: Settings,
    error: Exception,
    code: str,
) -> None:
    kinds = _kinds(_raise(error))
    service.queue_due(session, kinds, NOW)
    run_id = service.claim(session, NOW)
    assert run_id is not None
    service.execute(factory, kinds, settings, run_id, NOW)
    [run] = _runs(session)
    assert (run.state, run.error) == (RunState.FAILED, code)
    assert run.finished_at is not None


def test_a_run_left_by_a_restart_is_closed(session: Session, ready: Job) -> None:
    service.queue_due(session, _kinds(_ok), NOW)
    service.claim(session, NOW)
    service.close_interrupted(session)
    [run] = _runs(session)
    assert (run.state, run.error) == (RunState.FAILED, "interrupted")


def _wait(condition: Callable[[], bool]) -> None:
    limit = time.monotonic() + 5
    while not condition():
        assert time.monotonic() < limit, "timed out"
        time.sleep(0.01)


def test_scheduler_runs_one_job_at_a_time_and_waits_at_stop(
    session: Session,
    ready: Job,
    factory: sessionmaker[Session],
    settings: Settings,
    sign_in: SignIn,
) -> None:
    user = sign_in()
    active, most = 0, 0
    lock = threading.Lock()

    def slow(context: JobContext) -> dict[str, int]:
        nonlocal active, most
        with lock:
            active += 1
            most = max(most, active)
        time.sleep(0.02)
        with lock:
            active -= 1
        return {}

    service.queue_manual(session, ready, user, [date(2026, 4, d) for d in (1, 2, 3)])
    scheduler = Scheduler(factory, _kinds(slow), settings, clock=lambda: NOW, interval=60)
    scheduler.start()
    _wait(lambda: all(r.state is RunState.OK for r in _runs(session)))
    service.queue_manual(session, ready, user)
    scheduler.wake()
    _wait(lambda: _runs(session)[-1].state is not RunState.QUEUED)
    scheduler.stop()
    runs = _runs(session)
    assert [r.state for r in runs] == [RunState.OK] * 5  # 3 days, the planned one, by hand
    assert most == 1


def test_api(client: TestClient, session: Session, sign_in: SignIn) -> None:
    sign_in(Role.OPERATOR)
    service.ensure_jobs(session, JOB_KINDS, NOW)
    [sync] = [j for j in client.get("/api/jobs").json() if j["kind"] == "meter-sync"]
    url = f"/api/jobs/{sync['id']}"
    assert client.put(url, json={"schedule": "x", "enabled": True}).json()["field"] == "schedule"
    off = client.put(url, json={"schedule": "07:10", "enabled": False}).json()
    assert (off["schedule"], off["next_run_at"]) == ("07:10", None)
    assert len(client.post(f"{url}/run", json={}).json()) == 1
    days = {"first": "2026-04-01", "last": "2026-04-05"}
    assert len(client.post(f"{url}/run", json=days).json()) == 5
    years = {"first": "2020-01-01", "last": "2026-04-05"}
    assert client.post(f"{url}/run", json=years).json()["code"] == "range_too_long"
    runs = client.get("/api/jobs/runs").json()
    assert (len(runs), runs[0]["target_day"]) == (6, "2026-04-05")
    assert client.get(f"/api/jobs/runs/{runs[0]['id']}/log").json() == {"log": ""}


def test_api_hides_other_organizations(
    client: TestClient, session: Session, sign_in: SignIn
) -> None:
    other = Organization(name="Other", kind=OrganizationKind.SUPPLIER)
    session.add(other)
    session.commit()
    user = sign_in()
    service.ensure_jobs(session, JOB_KINDS, NOW)
    foreign = session.scalars(select(Job).where(Job.organization_id == other.id)).first()
    assert foreign is not None
    [run] = service.queue_manual(session, foreign, user)
    assert all(j["id"] != foreign.id for j in client.get("/api/jobs").json())
    assert client.post(f"/api/jobs/{foreign.id}/run", json={}).status_code == 404
    assert client.get("/api/jobs/runs").json() == []
    assert client.get(f"/api/jobs/runs/{run.id}/log").status_code == 404


def test_viewer_cannot_run(client: TestClient, session: Session, sign_in: SignIn) -> None:
    sign_in(Role.VIEWER)
    service.ensure_jobs(session, JOB_KINDS, NOW)
    job = client.get("/api/jobs").json()[0]
    assert client.post(f"/api/jobs/{job['id']}/run", json={}).status_code == 403


def _sync(session: Session, user: User, settings: Settings, backfill: bool = False) -> JobContext:
    return JobContext(
        session=session,
        settings=settings,
        organization_id=user.organization_id,
        day=date(2026, 4, 10),
        now=NOW,
        backfill=backfill,
        parameters={"days_back": 1},
    )


def test_meter_sync(
    session: Session,
    sign_in: SignIn,
    settings: Settings,
    sim_http: TestClient,
    sim_clock: SimClock,
) -> None:
    user = sign_in()
    seed_master_data(session, user, settings)
    function = JOB_KINDS["meter-sync"].function
    assert function(_sync(session, user, settings)) == {"meters": 2, "new": 62, "changed": 0}
    sim_clock.now += timedelta(hours=3)
    again = function(_sync(session, user, settings, backfill=True))
    assert again == {"meters": 2, "new": 6, "changed": 0}


def test_meter_sync_goes_on_after_a_failure(
    session: Session, sign_in: SignIn, settings: Settings, sim_http: TestClient
) -> None:
    from gridowl.connectors.models import ConnectorAccount

    user = sign_in()
    seed_master_data(session, user, settings)
    session.scalars(select(ConnectorAccount)).first().enabled = False  # type: ignore[union-attr]
    session.commit()
    context = _sync(session, user, settings)
    assert JOB_KINDS["meter-sync"].function(context)["meters"] == 1
    assert context.error == "connector_disabled"
