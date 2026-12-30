# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Tables of the forecast module."""

from datetime import date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from gridowl.core.db import UtcDateTime, str_enum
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


class ForecastModel(OwnedRecord):
    """A trained model of a settlement unit. The trees are files named by their hash."""

    __tablename__ = "forecast_model"
    __table_args__ = (
        UniqueConstraint("settlement_unit_id", "version"),
        Index(
            "ix_forecast_model_active",
            "settlement_unit_id",
            unique=True,
            sqlite_where=text("active"),
            postgresql_where=text("active"),
        ),
    )

    settlement_unit_id: Mapped[int] = mapped_column(ForeignKey("settlement_unit.id"))
    version: Mapped[int]
    trained_at: Mapped[datetime] = mapped_column(UtcDateTime)
    first_day: Mapped[date]
    last_day: Mapped[date]
    features_version: Mapped[str] = mapped_column(String(16))
    data_hash: Mapped[str] = mapped_column(String(64))
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON)
    members: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    active: Mapped[bool]


class Backtest(OwnedRecord):
    """Errors of a replay over past days; `results` is what `backtest.summarize` gives."""

    __tablename__ = "backtest"

    settlement_unit_id: Mapped[int] = mapped_column(ForeignKey("settlement_unit.id"))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    first_day: Mapped[date]
    last_day: Mapped[date]
    horizon: Mapped[int]
    features_version: Mapped[str] = mapped_column(String(16))
    results: Mapped[dict[str, Any]] = mapped_column(JSON)
