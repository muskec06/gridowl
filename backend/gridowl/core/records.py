# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Create, read and update rows that belong to an organization, with audit entries."""

from datetime import date, datetime
from typing import Any, ClassVar

from pydantic import BaseModel
from sqlalchemy import ForeignKey, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column

from gridowl.core import audit
from gridowl.core.db import Base, RecordMixin
from gridowl.core.errors import Problem, not_found
from gridowl.core.models import User


class OwnedRecord(RecordMixin, Base):
    """Base of every table whose rows belong to one organization."""

    __abstract__ = True
    # columns that never appear in the audit log
    audit_hidden: ClassVar[frozenset[str]] = frozenset()

    organization_id: Mapped[int] = mapped_column(ForeignKey("organization.id"), index=True)


def snapshot(row: OwnedRecord) -> dict[str, Any]:
    """Column values of a row as JSON, for the audit log."""

    def plain(value: Any) -> Any:
        return value.isoformat() if isinstance(value, date | datetime) else value

    skip = {"id", "organization_id", "created_at", "updated_at"} | row.audit_hidden
    return {c.key: plain(getattr(row, c.key)) for c in row.__table__.columns if c.key not in skip}


def get_own[T: OwnedRecord](session: Session, model: type[T], row_id: int, user: User) -> T:
    row = session.get(model, row_id)
    if row is None or row.organization_id != user.organization_id:
        raise not_found()
    return row


def list_own[T: OwnedRecord](session: Session, model: type[T], user: User) -> list[T]:
    query = select(model).where(model.organization_id == user.organization_id).order_by(model.id)
    return list(session.scalars(query))


def _apply(session: Session, row: OwnedRecord, data: BaseModel, user: User) -> None:
    """Copy the input to the row; a reference must point into the user's organization."""
    for name, value in data.model_dump().items():
        for key in row.__table__.columns[name].foreign_keys:
            target = next(
                m.class_ for m in Base.registry.mappers if m.local_table is key.column.table
            )
            if value is not None:
                try:
                    # what is half applied is written, and its errors told, by _flush
                    with session.no_autoflush:
                        get_own(session, target, value, user)
                except Problem:
                    raise Problem(
                        "unknown_reference", f"{name}: no such record", status=422, field=name
                    ) from None
        setattr(row, name, value)


def _flush(session: Session) -> None:
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        raise Problem("duplicate", "a record with the same name or code exists") from None


def create[T: OwnedRecord](session: Session, model: type[T], data: BaseModel, user: User) -> T:
    row = model(organization_id=user.organization_id)
    _apply(session, row, data, user)
    session.add(row)
    _flush(session)
    audit.record(session, "create", model.__tablename__, row.id, user=user, after=snapshot(row))
    session.commit()
    return row


def delete[T: OwnedRecord](session: Session, model: type[T], row_id: int, user: User) -> None:
    row = get_own(session, model, row_id, user)
    audit.record(session, "delete", model.__tablename__, row.id, user=user, before=snapshot(row))
    session.delete(row)
    session.commit()


def update[T: OwnedRecord](
    session: Session, model: type[T], row_id: int, data: BaseModel, user: User
) -> T:
    row = get_own(session, model, row_id, user)
    before = snapshot(row)
    _apply(session, row, data, user)
    _flush(session)
    after = snapshot(row)
    if after != before:
        changed = {k for k in after if after[k] != before[k]}
        audit.record(
            session,
            "update",
            model.__tablename__,
            row.id,
            user=user,
            before={k: before[k] for k in changed},
            after={k: after[k] for k in changed},
        )
    session.commit()
    return row
