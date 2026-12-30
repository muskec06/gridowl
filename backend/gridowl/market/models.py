# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Published values of the market. They are the same for everybody, so no organization owns them."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import Index, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from gridowl.core.db import Base, UtcDateTime, str_enum


class Series(StrEnum):
    PTF = "ptf"  # day-ahead price, TRY/MWh
    SMF = "smf"  # system marginal price, TRY/MWh
    DIRECTION = "direction"  # -1 the system lacked energy, 0 balanced, 1 it had too much
    # the same two as the system operator says them, to hold against the published ones
    TPYS_SMF = "tpys_smf"
    TPYS_DIRECTION = "tpys_direction"


class MarketValue(Base):
    """One version of one hour of a series. Exactly one version of an hour is current."""

    __tablename__ = "market_value"
    __table_args__ = (
        UniqueConstraint("series", "hour", "version"),
        Index(
            "ix_market_value_current",
            "series",
            "hour",
            unique=True,
            sqlite_where=text("current"),
            postgresql_where=text("current"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    series: Mapped[Series] = mapped_column(str_enum(Series))
    hour: Mapped[datetime] = mapped_column(UtcDateTime)
    version: Mapped[int]
    current: Mapped[bool]
    value: Mapped[float]
    final: Mapped[bool]  # False: published, but still open to objections
    received_at: Mapped[datetime] = mapped_column(UtcDateTime)
