# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The one way to write the audit log."""

from typing import Any

from sqlalchemy.orm import Session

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
