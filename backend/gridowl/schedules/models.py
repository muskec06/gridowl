# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""What was given to the system operator."""

from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import JSON, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from gridowl.connectors.base import Regulation, Shortfall
from gridowl.connectors.outbox import OPEN_SQL, SendingRecord
from gridowl.core.db import UtcDateTime, str_enum
from gridowl.core.records import OwnedRecord


class NoticeKind(StrEnum):
    SCHEDULE = "schedule"  # KGÜP
    AVAILABILITY = "availability"  # EAK


class ScheduleSending(SendingRecord):
    """One attempt to give the KGÜP or the EAK of a unit's day to TPYS, or the finding that it has
    it already."""

    __tablename__ = "schedule_sending"
    __table_args__ = (
        Index("ix_schedule_sending_day", "settlement_unit_id", "day", "kind"),
        # the claim that keeps two people, or two clicks, from sending at once
        Index(
            "ix_schedule_sending_open",
            "settlement_unit_id",
            "day",
            "kind",
            unique=True,
            sqlite_where=text(OPEN_SQL),
            postgresql_where=text(OPEN_SQL),
        ),
    )

    settlement_unit_id: Mapped[int] = mapped_column(ForeignKey("settlement_unit.id"))
    party_id: Mapped[int] = mapped_column(ForeignKey("party.id"))  # in whose name
    day: Mapped[date]
    kind: Mapped[NoticeKind] = mapped_column(str_enum(NoticeKind))
    found: Mapped[bool]  # it was there already; nothing was sent from here
    # 24 values; production positive, consumption negative
    megawatts: Mapped[list[float]] = mapped_column(JSON)
    before: Mapped[list[float] | None] = mapped_column(JSON)  # what TPYS held before
    # what a person said about missing power, and why the EAK changes after its window
    reason: Mapped[Shortfall | None] = mapped_column(str_enum(Shortfall))
    explanation: Mapped[str | None] = mapped_column(String(250))
    sources: Mapped[list[int]] = mapped_column(JSON)  # approved plans, or the approved offer


class UnitInstruction(OwnedRecord):
    """One version of an instruction of the system operator (YAL, YAT). At most one version of a
    number is current; none is when TPYS no longer has it."""

    __tablename__ = "unit_instruction"
    __table_args__ = (
        UniqueConstraint("settlement_unit_id", "number", "version"),
        Index(
            "ix_unit_instruction_current",
            "settlement_unit_id",
            "number",
            unique=True,
            sqlite_where=text("current"),
            postgresql_where=text("current"),
        ),
    )

    settlement_unit_id: Mapped[int] = mapped_column(ForeignKey("settlement_unit.id"))
    number: Mapped[str] = mapped_column(String(64))  # as TPYS gives it
    version: Mapped[int]
    current: Mapped[bool]
    regulation: Mapped[Regulation] = mapped_column(str_enum(Regulation))
    start_at: Mapped[datetime] = mapped_column(UtcDateTime)
    end_at: Mapped[datetime] = mapped_column(UtcDateTime)
    megawatts: Mapped[float]  # the change, always positive
    received_at: Mapped[datetime] = mapped_column(UtcDateTime)
