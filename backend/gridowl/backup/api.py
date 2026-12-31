# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Backups, for the admins of the organization that runs the installation."""

from datetime import datetime

from fastapi import APIRouter, Request, status
from pydantic import BaseModel

from gridowl.backup import service
from gridowl.backup.keeper import Keeper
from gridowl.core import audit
from gridowl.core.auth import HostUser
from gridowl.core.db import SessionDep
from gridowl.core.errors import Problem
from gridowl.core.time import utc_now
from gridowl.settings import Settings

router = APIRouter(tags=["backup"])


class BackupOut(BaseModel):
    at: datetime
    size: int


class BackupsOut(BaseModel):
    on: bool  # a place for them is set up
    late: bool
    busy: bool
    failed_at: datetime | None  # the last try, when it failed
    backups: list[BackupOut]


@router.get("/backups")
def backups(request: Request, _user: HostUser) -> BackupsOut:
    settings: Settings = request.app.state.settings
    keeper: Keeper | None = request.app.state.keeper
    return BackupsOut(
        on=service.possible(settings),
        late=service.late(settings, utc_now()),
        busy=keeper is not None and keeper.busy,
        failed_at=keeper.failed_at if keeper else None,
        backups=[BackupOut(at=row.at, size=row.size) for row in service.listed(settings)],
    )


@router.post("/backups", status_code=status.HTTP_202_ACCEPTED)
def back_up_now(request: Request, user: HostUser, session: SessionDep) -> None:
    keeper: Keeper | None = request.app.state.keeper
    if keeper is None:
        raise Problem("no_backups", "backups are not set up")
    audit.record(session, "ask_backup", "installation", user=user)
    session.commit()
    keeper.ask()
