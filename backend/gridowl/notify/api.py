# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Notification endpoints. Everything here is a person's own."""

from datetime import date, datetime
from typing import Any

from fastapi import APIRouter, Request, status
from pydantic import BaseModel, ConfigDict

from gridowl.core.auth import CurrentUser
from gridowl.core.db import SessionDep
from gridowl.core.time import utc_now
from gridowl.notify import service
from gridowl.notify.models import Kind
from gridowl.settings import Settings

router = APIRouter(tags=["notify"])


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: Kind
    day: date
    data: dict[str, Any]
    created_at: datetime
    read_at: datetime | None


class ListOut(BaseModel):
    unread: int
    items: list[NotificationOut]  # newest first


class ReadIn(BaseModel):
    up_to: int  # id of the newest one seen


class SettingsBody(BaseModel):
    email: bool
    muted: list[Kind]


class SettingsOut(SettingsBody):
    mail_server: bool  # whether the installation sends mail at all


@router.get("/notifications")
def notifications(user: CurrentUser, session: SessionDep) -> ListOut:
    now = utc_now()
    rows = service.recent(session, user, now)
    return ListOut(
        unread=service.unread(session, user, now),
        items=[NotificationOut.model_validate(row) for row in rows],
    )


@router.post("/notifications/read", status_code=status.HTTP_204_NO_CONTENT)
def read_notifications(data: ReadIn, user: CurrentUser, session: SessionDep) -> None:
    service.mark_read(session, user, data.up_to, utc_now())


@router.get("/notification-settings")
def notification_settings(user: CurrentUser, session: SessionDep, request: Request) -> SettingsOut:
    row = service.settings_of(session, user)
    settings: Settings = request.app.state.settings
    muted = [Kind(kind) for kind in row.muted]
    return SettingsOut(email=row.email, muted=muted, mail_server=bool(settings.smtp_host))


@router.put("/notification-settings")
def change_notification_settings(
    data: SettingsBody, user: CurrentUser, session: SessionDep, request: Request
) -> SettingsOut:
    """Also for a viewer: these are the person's own."""
    service.set_settings(session, user, data.email, data.muted)
    return notification_settings(user, session, request)
