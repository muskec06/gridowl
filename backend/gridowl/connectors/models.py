# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Accounts of external systems."""

from datetime import datetime
from enum import StrEnum
from typing import ClassVar

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from gridowl.connectors.base import WriteMode
from gridowl.core.db import UtcDateTime, str_enum
from gridowl.core.records import OwnedRecord


class ConnectorKind(StrEnum):
    ARIL = "aril"  # metering portal
    GOP = "gop"  # EPİAŞ day-ahead market, signed in through CAS
    TPYS = "tpys"  # TEİAŞ balancing market: schedules and availability
    EPYS = "epys"  # EPİAŞ settlement, signed in through CAS


# systems to which something can be sent, in the name of a participant
SENDING_KINDS = frozenset({ConnectorKind.GOP, ConnectorKind.TPYS})
# systems in which every participant has a user of its own
PARTICIPANT_KINDS = SENDING_KINDS | {ConnectorKind.EPYS}


class ConnectorAccount(OwnedRecord):
    __tablename__ = "connector_account"
    __table_args__ = (UniqueConstraint("organization_id", "name"),)
    audit_hidden: ClassVar[frozenset[str]] = frozenset(
        {"secret", "last_ok_at", "last_error_at", "last_error"}
    )

    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[ConnectorKind] = mapped_column(str_enum(ConnectorKind))
    base_url: Mapped[str] = mapped_column(String(300))
    user_name: Mapped[str] = mapped_column(String(200))
    secret: Mapped[str] = mapped_column(String(1000))  # encrypted, see core/secrets.py
    enabled: Mapped[bool] = mapped_column(default=True)
    # the market participant it belongs to; needed to send
    party_id: Mapped[int | None] = mapped_column(ForeignKey("party.id"))
    # whether a person may send through it; only an admin changes this, never code
    mode: Mapped[WriteMode] = mapped_column(
        str_enum(WriteMode), default=WriteMode.PREPARE, server_default=WriteMode.PREPARE.value
    )
    last_ok_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    last_error_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    last_error: Mapped[str | None] = mapped_column(String(64))  # ConnectorError.code
