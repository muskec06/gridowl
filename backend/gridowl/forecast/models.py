# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Tables of the forecast module."""

from datetime import date
from enum import StrEnum

from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from gridowl.core.db import str_enum
from gridowl.core.records import OwnedRecord


class DayType(StrEnum):
    NORMAL = "normal"
    EVE = "eve"  # half day before a religious holiday
    FIRST_DAY = "first_day"  # of a religious holiday; nearly everything is closed
    RELIGIOUS = "religious"  # the days after the first
    NEW_YEAR = "new_year"
    FIXED = "fixed"  # the other public holidays
    BRIDGE = "bridge"  # one working day between a holiday and a day off

    @property
    def is_holiday(self) -> bool:
        return self not in (DayType.NORMAL, DayType.EVE, DayType.BRIDGE)


class HolidayChange(OwnedRecord):
    """A day the organization sees differently from the built-in calendar."""

    __tablename__ = "holiday_change"
    __table_args__ = (UniqueConstraint("organization_id", "day"),)

    day: Mapped[date]
    type: Mapped[DayType] = mapped_column(str_enum(DayType))
    name: Mapped[str | None] = mapped_column(String(100))
