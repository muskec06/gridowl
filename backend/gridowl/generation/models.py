# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Outages of the plants, and their plans in versions."""

from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from gridowl.core.db import Base, UtcDateTime, str_enum
from gridowl.core.records import OwnedRecord


class OutageReason(StrEnum):
    MAINTENANCE = "maintenance"
    FAULT = "fault"
    WATER = "water"
    OTHER = "other"


class Outage(OwnedRecord):
    """A time in which a plant cannot give its installed power."""

    __tablename__ = "outage"

    plant_id: Mapped[int] = mapped_column(ForeignKey("plant.id"), index=True)
    start_at: Mapped[datetime] = mapped_column(UtcDateTime)
    end_at: Mapped[datetime | None] = mapped_column(UtcDateTime)  # None: nobody knows yet
    available_mw: Mapped[float]  # what the whole plant can still give
    reason: Mapped[OutageReason] = mapped_column(str_enum(OutageReason))
    note: Mapped[str | None] = mapped_column(String(500))
    # entered by mistake or called off: kept, but counts for nothing
    withdrawn: Mapped[bool] = mapped_column(default=False)


class PlanState(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    CANCELLED = "cancelled"  # a newer version has taken its place


class PlanSource(StrEnum):
    MANUAL = "manual"  # starts with zeros
    YESTERDAY = "yesterday"  # the plan of the day before, cut to what is available
    AVAILABLE = "available"  # everything the plant can give
    COPY = "copy"  # of another version of the day


class Plan(OwnedRecord):
    """What a plant is meant to give on a delivery day; one version."""

    __tablename__ = "plan"
    __table_args__ = (
        UniqueConstraint("plant_id", "day", "version"),
        *(
            Index(
                f"ix_plan_one_{state}",
                "plant_id",
                "day",
                unique=True,
                sqlite_where=text(f"state = '{state}'"),
                postgresql_where=text(f"state = '{state}'"),
            )
            for state in ("draft", "approved")
        ),
    )

    plant_id: Mapped[int] = mapped_column(ForeignKey("plant.id"))
    day: Mapped[date]
    version: Mapped[int]
    state: Mapped[PlanState] = mapped_column(str_enum(PlanState), default=PlanState.DRAFT)
    source: Mapped[PlanSource] = mapped_column(str_enum(PlanSource))
    note: Mapped[str | None] = mapped_column(String(500))
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("user_account.id"))
    approved_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    approved_by_id: Mapped[int | None] = mapped_column(ForeignKey("user_account.id"))
    hours: Mapped[list["PlanHour"]] = relationship(
        order_by="PlanHour.hour", cascade="all, delete-orphan"
    )


class PlanHour(Base):
    __tablename__ = "plan_hour"

    plan_id: Mapped[int] = mapped_column(ForeignKey("plan.id"), primary_key=True)
    hour: Mapped[datetime] = mapped_column(UtcDateTime, primary_key=True)
    tenths: Mapped[int]  # of a MW, so that sums and comparisons are exact

    @property
    def mw(self) -> float:
        return self.tenths / 10
