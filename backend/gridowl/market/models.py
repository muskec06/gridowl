# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Published values of the market. They are the same for everybody, so no organization owns them."""

from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import Index, String, UniqueConstraint, text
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


class ParameterKind(StrEnum):
    """Numbers that the regulator sets."""

    DAY_AHEAD_MIN = "day_ahead_min"  # lowest price of the day-ahead market, TRY/MWh
    DAY_AHEAD_MAX = "day_ahead_max"
    BALANCING_MAX = "balancing_max"
    FLOOR = "floor"  # V, TRY/MWh: the least a shortage is charged with
    FEE = "fee"  # B, TRY/MWh: paid for a surplus when prices are below V
    SAME_WAY = "same_way"  # k and l for whoever worsens the state of the system, a share of 1
    OTHER_WAY = "other_way"  # the same for whoever does not
    # the charge for leaving the schedule (KÜPST): what is free, as a share of the schedule,
    TOLERANCE_CONSUMPTION = "tolerance_consumption"
    TOLERANCE_SOLAR = "tolerance_solar"
    TOLERANCE_OTHER = "tolerance_other"
    TOLERANCE_UNLICENSED = "tolerance_unlicensed"
    # and what the rest costs, as a share of the higher price
    DEVIATION_CONSUMPTION = "deviation_consumption"
    DEVIATION_LICENSED = "deviation_licensed"
    DEVIATION_UNLICENSED = "deviation_unlicensed"
    DEVIATION_FLOOR = "deviation_floor"  # TRY/MWh: the least that price counts


class MarketParameter(Base):
    """A number added on this installation; those gridowl comes with are in `parameters.py`."""

    __tablename__ = "market_parameter"
    __table_args__ = (UniqueConstraint("kind", "valid_from"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[ParameterKind] = mapped_column(str_enum(ParameterKind))
    valid_from: Mapped[date]  # first delivery day
    value: Mapped[float]
    source: Mapped[str] = mapped_column(String(200))  # the decision
