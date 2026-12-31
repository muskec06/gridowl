# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Organizations, users and the audit log."""

from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, ForeignKey, Index, String, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from gridowl.core.db import Base, RecordMixin, UtcDateTime, str_enum
from gridowl.core.time import utc_now


class OrganizationKind(StrEnum):
    SUPPLIER = "supplier"
    GENERATOR = "generator"
    AGGREGATOR = "aggregator"


class Role(StrEnum):
    ADMIN = "admin"
    OPERATOR = "operator"
    VIEWER = "viewer"


class Locale(StrEnum):
    TR = "tr"
    EN = "en"


class Organization(RecordMixin, Base):
    __tablename__ = "organization"

    name: Mapped[str] = mapped_column(String(200), unique=True)
    kind: Mapped[OrganizationKind] = mapped_column(str_enum(OrganizationKind))
    active: Mapped[bool] = mapped_column(default=True)
    second_factor_required: Mapped[bool] = mapped_column(default=False, server_default=false())
    # whoever made or changed an offer or a plan does not approve it
    separate_approval: Mapped[bool] = mapped_column(default=False, server_default=false())


class User(RecordMixin, Base):
    __tablename__ = "user_account"  # "user" is reserved in PostgreSQL

    organization_id: Mapped[int] = mapped_column(ForeignKey("organization.id"), index=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)  # stored lower-case
    name: Mapped[str] = mapped_column(String(200))
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[Role] = mapped_column(str_enum(Role))
    locale: Mapped[Locale] = mapped_column(str_enum(Locale), default=Locale.TR)
    active: Mapped[bool] = mapped_column(default=True)

    totp_secret: Mapped[str | None] = mapped_column(String(300))  # encrypted, core/secrets.py
    totp_step: Mapped[int | None]  # time step of the last code, so that each works once
    second_factor_since: Mapped[datetime | None] = mapped_column(UtcDateTime)  # None: off

    organization: Mapped[Organization] = relationship()

    @property
    def second_factor(self) -> bool:
        return self.second_factor_since is not None

    @property
    def second_factor_needed(self) -> bool:
        """The organization requires it and the person has none yet."""
        return self.organization.second_factor_required and not self.second_factor

    @property
    def invited(self) -> bool:
        """Has not chosen a password yet."""
        return self.password_hash == ""


class Invitation(Base):
    """A link with which a person chooses a password: new, or forgotten. Only its hash is kept."""

    __tablename__ = "invitation"

    user_id: Mapped[int] = mapped_column(ForeignKey("user_account.id"), primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime)


class RecoveryCode(Base):
    """Stands in for the phone, once; a used one is deleted. Only its hash is kept."""

    __tablename__ = "recovery_code"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user_account.id"), index=True)
    code_hash: Mapped[str] = mapped_column(String(64))


class AuthSession(Base):
    """A signed-in browser. Only a hash of the cookie value is stored."""

    __tablename__ = "auth_session"

    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user_account.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)
    last_used_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)

    user: Mapped[User] = relationship(lazy="joined")


class AuditLog(Base):
    """Append-only: rows are never updated or deleted."""

    __tablename__ = "audit_log"
    __table_args__ = (Index(None, "organization_id", "at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)
    organization_id: Mapped[int | None] = mapped_column(ForeignKey("organization.id"))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("user_account.id"))  # None: system
    action: Mapped[str] = mapped_column(String(64))
    object_type: Mapped[str] = mapped_column(String(64))
    object_id: Mapped[str | None] = mapped_column(String(64))
    before: Mapped[dict[str, Any] | None] = mapped_column(JSON(none_as_null=True))
    after: Mapped[dict[str, Any] | None] = mapped_column(JSON(none_as_null=True))
