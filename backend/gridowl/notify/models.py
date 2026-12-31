# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""What people are told, and what they want to be told."""

from datetime import date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from gridowl.core.db import Base, UtcDateTime, str_enum


class Kind(StrEnum):
    FORECAST_READY = "forecast_ready"
    FORECAST_FALLBACK = "forecast_fallback"  # made without the model
    READINGS_LATE = "readings_late"
    JOB_FAILED = "job_failed"
    OFFER_DUE = "offer_due"  # the target time is near and no offer is approved
    EAK_OUTDATED = "eak_outdated"  # an outage came, changed or ended after the EAK was sent
    NOTICE_TROUBLE = "notice_trouble"  # KGÜP or EAK is not, or not surely, at TPYS
    SETTLEMENT_CHANGED = "settlement_changed"  # a new version changed the approved energy
    FIELD_DIFFERS = "field_differs"  # a gateway and OSOS do not agree about yesterday
    LEFT_SCHEDULE = "left_schedule"  # yesterday had hours outside the tolerance of the KGÜP
    INVOICE_DUE = "invoice_due"  # an unpaid invoice is due soon or late
    COLLATERAL_SHORT = "collateral_short"
    JOB_LATE = "job_late"  # planned runs were not made or do not end
    SOURCE_SILENT = "source_silent"  # a connection or service gives nothing for long
    DISK_FULL = "disk_full"  # to the admins of the installation only
    BACKUP_LATE = "backup_late"  # to the admins of the installation only
    SEND_TROUBLE = "send_trouble"  # the offer is not, or not surely, at the market


class MailState(StrEnum):
    NONE = "none"  # not wanted, or no mail server
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"


class Notification(Base):
    """One event for one person. `data` holds names and counts, never quantities or prices."""

    __tablename__ = "notification"
    # once per day and subject; the constraint also serves the list of a person
    __table_args__ = (UniqueConstraint("user_id", "day", "kind", "subject"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organization.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user_account.id"))
    kind: Mapped[Kind] = mapped_column(str_enum(Kind))
    subject: Mapped[str] = mapped_column(String(64))  # which unit or job it is about
    day: Mapped[date]  # market day on which it happened
    data: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    read_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    mail: Mapped[MailState] = mapped_column(str_enum(MailState), index=True)


class NotificationSettings(Base):
    """One row per person who changed something; without it everything is on."""

    __tablename__ = "notification_settings"

    user_id: Mapped[int] = mapped_column(ForeignKey("user_account.id"), primary_key=True)
    email: Mapped[bool]
    muted: Mapped[list[str]] = mapped_column(JSON)  # values of Kind
