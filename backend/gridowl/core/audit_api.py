# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The audit log of the organization, for its admins. It is only ever read."""

from datetime import date, datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import select

from gridowl.core.auth import AdminUser
from gridowl.core.db import SessionDep
from gridowl.core.models import AuditLog, User
from gridowl.core.time import day_start

router = APIRouter(tags=["audit"])
PAGE = 100


class EntryOut(BaseModel):
    id: int
    at: datetime
    person: str | None  # None: gridowl itself
    action: str
    object_type: str
    object_id: str | None
    before: dict[str, Any] | None
    after: dict[str, Any] | None


class EntriesOut(BaseModel):
    entries: list[EntryOut]
    more: bool


class PersonOut(BaseModel):
    id: int
    name: str


class FiltersOut(BaseModel):
    people: list[PersonOut]
    object_types: list[str]


@router.get("/audit/filters")
def filters(user: AdminUser, session: SessionDep) -> FiltersOut:
    a = AuditLog
    types = select(a.object_type).where(a.organization_id == user.organization_id).distinct()
    people = select(User).where(User.organization_id == user.organization_id).order_by(User.name)
    return FiltersOut(
        people=[PersonOut(id=row.id, name=row.name) for row in session.scalars(people)],
        object_types=sorted(session.scalars(types)),
    )


@router.get("/audit")
def entries(
    user: AdminUser,
    session: SessionDep,
    first: date | None = None,
    last: date | None = None,
    person: int | None = None,
    object_type: Annotated[str | None, Query(max_length=64)] = None,
    before: int | None = None,
) -> EntriesOut:
    """The newest first; `before` is the last entry of the page before."""
    a = AuditLog
    query = (
        select(a, User.name)
        .outerjoin(User, User.id == a.user_id)
        .where(a.organization_id == user.organization_id)
        .order_by(a.id.desc())
        .limit(PAGE + 1)
    )
    if first:
        query = query.where(a.at >= day_start(first))
    if last:
        query = query.where(a.at < day_start(last + timedelta(days=1)))
    if person is not None:
        query = query.where(a.user_id == person)
    if object_type:
        query = query.where(a.object_type == object_type)
    if before is not None:
        query = query.where(a.id < before)
    rows = session.execute(query).all()
    return EntriesOut(
        entries=[
            EntryOut(
                id=row.id,
                at=row.at,
                person=name,
                action=row.action,
                object_type=row.object_type,
                object_id=row.object_id,
                before=row.before,
                after=row.after,
            )
            for row, name in rows[:PAGE]
        ],
        more=len(rows) > PAGE,
    )
