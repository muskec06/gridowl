# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The one way to write the audit log."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.core.errors import Problem
from gridowl.core.models import AuditLog, User


def record(
    session: Session,
    action: str,
    object_type: str,
    object_id: object = None,
    *,
    user: User | None = None,
    organization_id: int | None = None,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
) -> AuditLog:
    """Add a row to the caller's transaction, so the change and its record commit together."""
    row = AuditLog(
        action=action,
        object_type=object_type,
        object_id=None if object_id is None else str(object_id),
        user_id=user.id if user else None,
        organization_id=user.organization_id if user else organization_id,
        before=before,
        after=after,
    )
    session.add(row)
    return row


def worked_on(session: Session, object_type: str, object_id: int, user: User) -> bool:
    """Whether the person made or changed the record."""
    query = select(AuditLog.id).where(
        AuditLog.organization_id == user.organization_id,
        AuditLog.object_type == object_type,
        AuditLog.object_id == str(object_id),
        AuditLog.user_id == user.id,
        AuditLog.action.in_(("create", "update")),
    )
    return session.scalar(query.limit(1)) is not None


def refuse_own(session: Session, object_type: str, object_id: int, user: User) -> None:
    """Where an organization wants two people: whoever made or changed it does not approve it."""
    if user.organization.separate_approval and worked_on(session, object_type, object_id, user):
        raise Problem("own_work", "somebody else has to approve it")
