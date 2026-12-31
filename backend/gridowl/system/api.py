# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The state of the installation, for the admins of the organization that runs it."""

from datetime import datetime

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from gridowl import __version__
from gridowl.connectors import service as connectors
from gridowl.core.api import parts_of
from gridowl.core.auth import HostUser
from gridowl.core.db import SessionDep
from gridowl.core.models import Organization
from gridowl.core.time import day_start, market_day_period, utc_now
from gridowl.jobs import service as jobs
from gridowl.settings import Settings
from gridowl.system import service

router = APIRouter(tags=["system"])


class DiskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    total: int
    free: int
    tight: bool


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    on: bool
    newest: datetime | None
    silent: bool


class OrganizationOut(BaseModel):
    """Counts only: what another company does is not shown."""

    id: int
    name: str
    active: bool
    failed_jobs: int  # kinds with a failed run today
    late_jobs: int
    silent_connections: int


class SystemOut(BaseModel):
    version: str
    started_at: datetime
    parts: dict[str, bool]
    mail: bool
    disks: list[DiskOut]
    sources: list[SourceOut]
    organizations: list[OrganizationOut]


@router.get("/system")
def system(request: Request, session: SessionDep, _user: HostUser) -> SystemOut:
    settings: Settings = request.app.state.settings
    now = utc_now()
    today = day_start(market_day_period(now)[0])
    return SystemOut(
        version=__version__,
        started_at=request.app.state.started_at,
        parts=parts_of(request.app),
        mail=connectors.notifier(settings) is not None,
        disks=[DiskOut.model_validate(disk) for disk in service.disks(settings)],
        sources=[
            SourceOut.model_validate(source) for source in service.sources(session, settings, now)
        ],
        organizations=[
            OrganizationOut(
                id=row.id,
                name=row.name,
                active=row.active,
                failed_jobs=len(jobs.failed_kinds(session, row.id, today)),
                late_jobs=len(jobs.late_kinds(session, row.id, now)),
                silent_connections=len(connectors.silent(session, row.id, now)),
            )
            for row in session.scalars(select(Organization).order_by(Organization.id))
        ],
    )
