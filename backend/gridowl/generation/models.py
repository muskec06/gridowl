# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Outages of the plants."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from gridowl.core.db import UtcDateTime, str_enum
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
