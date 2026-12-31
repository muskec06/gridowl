# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""What the installation says about itself."""

import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import NamedTuple

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.connectors import service as connectors
from gridowl.connectors.models import ConnectorAccount, ConnectorKind
from gridowl.core.models import Organization, OrganizationKind, Role
from gridowl.job_kinds import JOB_KINDS
from gridowl.jobs import service as jobs
from gridowl.jobs.models import Job, JobRun, RunState
from gridowl.market.models import MarketValue, Series
from gridowl.notify import events
from gridowl.notify.models import Kind
from gridowl.settings import Settings
from gridowl.system import service

NOW = datetime(2026, 3, 10, 9, 0, tzinfo=UTC)


class Usage(NamedTuple):
    total: int
    used: int
    free: int


def _price(session: Session, hour: datetime) -> None:
    session.add(
        MarketValue(
            series=Series.PTF,
            hour=hour,
            version=1,
            current=True,
            value=1.0,
            final=True,
            received_at=hour,
        )
    )
    session.commit()


def _silent(session: Session, settings: Settings, now: datetime) -> list[str]:
    return [row.name for row in service.sources(session, settings, now) if row.silent]


def test_a_source_is_silent_only_after_it_gave_something(
    session: Session, settings: Settings
) -> None:
    assert _silent(session, settings, NOW) == []
    _price(session, NOW)
    assert _silent(session, settings, NOW + timedelta(minutes=30)) == []
    later = NOW + timedelta(hours=2)
    assert _silent(session, settings, later) == ["ptf"]
    off = settings.model_copy(update={"transparency_url": ""})
    assert _silent(session, off, later) == []
    [event] = events.of_installation(session, settings, later)
    assert (event.kind, event.data, event.admins_only) == (
        Kind.SOURCE_SILENT,
        {"source": "ptf"},
        True,
    )


def test_a_full_disk_is_told(
    session: Session, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    free = 3 * 1024**3

    def usage(_path: Path) -> Usage:
        return Usage(20 * 1024**3, 0, free)

    monkeypatch.setattr(shutil, "disk_usage", usage)
    assert events.of_installation(session, settings, NOW) == []
    free = 1024**3
    assert [event.kind for event in events.of_installation(session, settings, NOW)] == [
        Kind.DISK_FULL
    ]


def test_a_connection_that_only_fails_is_silent(
    session: Session, organization: Organization
) -> None:
    account = ConnectorAccount(
        organization_id=organization.id,
        name="Portal",
        kind=ConnectorKind.ARIL,
        base_url="http://sim",
        user_name="u",
        secret="s",
        last_ok_at=NOW,
        last_error_at=NOW + timedelta(hours=1),
    )
    session.add(account)
    session.commit()
    assert connectors.silent(session, organization.id, NOW + timedelta(hours=25)) == []
    assert connectors.silent(session, organization.id, NOW + timedelta(hours=27)) == [account]
    # one that nobody uses has no error either
    account.last_error_at = None
    session.commit()
    assert connectors.silent(session, organization.id, NOW + timedelta(days=9)) == []


def test_jobs_that_were_not_made(session: Session, organization: Organization) -> None:
    jobs.ensure_jobs(session, {"payments": JOB_KINDS["payments"]}, NOW)
    job = session.scalars(select(Job)).one()  # at every hour's fortieth minute
    planned = NOW + timedelta(minutes=40)

    def late(now: datetime) -> bool:
        return jobs.late_kinds(session, organization.id, now) == ["payments"]

    assert not late(planned)
    assert not late(planned + timedelta(minutes=29))
    assert late(planned + timedelta(minutes=30))
    [event] = events.of_jobs(session, organization.id, planned + timedelta(minutes=30))
    assert event.data == {"jobs": 1}

    run = JobRun(job_id=job.id, planned_for=planned, target_day=NOW.date(), state=RunState.QUEUED)
    session.add(run)
    session.commit()
    assert late(planned + timedelta(minutes=30))
    run.state, run.started_at = RunState.RUNNING, planned
    session.commit()
    assert not late(planned + timedelta(minutes=30))
    # an hourly job is asked about its newest time; that one is missing now
    assert late(planned + timedelta(hours=2))
    job.enabled = False
    session.commit()
    assert not late(planned + timedelta(hours=2))


def test_a_run_that_does_not_end(session: Session, organization: Organization) -> None:
    jobs.ensure_jobs(session, {"cleanup": JOB_KINDS["session-cleanup"]}, NOW)
    job = session.scalars(select(Job)).one()  # once a day, at 03:40 local
    planned = datetime(2026, 3, 11, 0, 40, tzinfo=UTC)
    run = JobRun(
        job_id=job.id,
        planned_for=planned,
        target_day=NOW.date(),
        state=RunState.RUNNING,
        started_at=planned,
    )
    session.add(run)
    session.commit()
    assert jobs.late_kinds(session, organization.id, planned + timedelta(hours=2)) == []
    late = jobs.late_kinds(session, organization.id, planned + timedelta(hours=4))
    assert late == ["session-cleanup"]


def test_only_the_host_sees_the_state(
    client: TestClient, session: Session, sign_in: SignIn
) -> None:
    host = sign_in(Role.ADMIN)
    other = Organization(name="Other", kind=OrganizationKind.SUPPLIER)
    session.add(other)
    session.commit()
    state = client.get("/api/system").json()
    assert state["parts"] == {"database": True}
    assert [row["name"] for row in state["organizations"]] == [host.organization.name, "Other"]
    assert [row["name"] for row in state["sources"]] == ["ptf", "smf", "weather"]
    assert len(state["disks"]) == 1
    sign_in(Role.OPERATOR)
    assert client.get("/api/system").status_code == 403
