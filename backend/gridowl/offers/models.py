# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Day-ahead offers, in versions."""

from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import JSON, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from gridowl.core.db import Base, UtcDateTime, str_enum
from gridowl.core.records import OwnedRecord


class OfferState(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    CANCELLED = "cancelled"  # a newer version has taken its place


class OfferSource(StrEnum):
    FORECAST = "forecast"
    MANUAL = "manual"
    COPY = "copy"  # of another version of the day


class OfferSettings(OwnedRecord):
    """What new offers of an organization start with, and when a person is warned."""

    __tablename__ = "offer_settings"
    __table_args__ = (UniqueConstraint("organization_id"),)

    # TRY/MWh; empty until somebody enters the day-ahead market's current limits
    min_price: Mapped[float | None]
    max_price: Mapped[float | None]
    warn_forecast_percent: Mapped[float] = mapped_column(default=15.0)
    warn_week_percent: Mapped[float] = mapped_column(default=30.0)


class LoopDeadlines(OwnedRecord):
    """Until when each step of the daily loop should be done: local clock time, HH:MM, on the day
    before delivery. The organization's own targets, not the market's gates."""

    __tablename__ = "loop_deadlines"
    __table_args__ = (UniqueConstraint("organization_id"),)

    readings: Mapped[str] = mapped_column(String(5))
    forecast: Mapped[str] = mapped_column(String(5))
    prepared: Mapped[str] = mapped_column(String(5))
    approved: Mapped[str] = mapped_column(String(5))
    exported: Mapped[str] = mapped_column(String(5))
    scheduled: Mapped[str] = mapped_column(String(5), server_default="15:00")


class Offer(OwnedRecord):
    """A price-independent hourly offer: the same quantity at both price levels. Only a draft can
    change; after that a new version follows."""

    __tablename__ = "offer"
    __table_args__ = (
        UniqueConstraint("settlement_unit_id", "day", "version"),
        *(
            Index(
                f"ix_offer_one_{state}",
                "settlement_unit_id",
                "day",
                unique=True,
                sqlite_where=text(f"state = '{state}'"),
                postgresql_where=text(f"state = '{state}'"),
            )
            for state in ("draft", "approved")
        ),
    )

    settlement_unit_id: Mapped[int] = mapped_column(ForeignKey("settlement_unit.id"))
    day: Mapped[date]
    version: Mapped[int]
    state: Mapped[OfferState] = mapped_column(str_enum(OfferState), default=OfferState.DRAFT)
    source: Mapped[OfferSource] = mapped_column(str_enum(OfferSource))
    forecast_run_id: Mapped[int | None] = mapped_column(ForeignKey("forecast_run.id"))
    min_price: Mapped[float | None]
    max_price: Mapped[float | None]
    note: Mapped[str | None] = mapped_column(String(500))
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("user_account.id"))
    approved_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    approved_by_id: Mapped[int | None] = mapped_column(ForeignKey("user_account.id"))
    hours: Mapped[list["OfferHour"]] = relationship(
        order_by="OfferHour.hour", cascade="all, delete-orphan"
    )


class OfferHour(Base):
    __tablename__ = "offer_hour"

    offer_id: Mapped[int] = mapped_column(ForeignKey("offer.id"), primary_key=True)
    hour: Mapped[datetime] = mapped_column(UtcDateTime, primary_key=True)
    lots: Mapped[int]


class SendState(StrEnum):
    SENDING = "sending"  # on its way, or the program ended meanwhile
    UNKNOWN = "unknown"  # no clear answer: the market must be read
    CONFIRMED = "confirmed"  # read back: the market holds these numbers
    DIFFERENT = "different"  # the market holds something else
    FAILED = "failed"  # the market does not have it


class OfferSending(OwnedRecord):
    """One attempt to give the approved offers of a day to the market, or the finding that it has
    them already. The market holds one offer per participant, so its units go out as one."""

    __tablename__ = "offer_sending"
    __table_args__ = (
        Index("ix_offer_sending_day", "party_id", "day"),
        # the claim that keeps two people, or two clicks, from sending at once
        Index(
            "ix_offer_sending_open",
            "party_id",
            "day",
            unique=True,
            sqlite_where=text("state IN ('sending', 'unknown')"),
            postgresql_where=text("state IN ('sending', 'unknown')"),
        ),
    )

    party_id: Mapped[int] = mapped_column(ForeignKey("party.id"))  # the participant
    connector_account_id: Mapped[int] = mapped_column(ForeignKey("connector_account.id"))
    day: Mapped[date]
    state: Mapped[SendState] = mapped_column(str_enum(SendState))
    # what the market's support asks for; empty when nothing was sent
    transaction: Mapped[str | None] = mapped_column(String(36))
    started_at: Mapped[datetime] = mapped_column(UtcDateTime)
    started_by_id: Mapped[int | None] = mapped_column(ForeignKey("user_account.id"))
    checked_at: Mapped[datetime | None] = mapped_column(UtcDateTime)  # when the market was read
    offer_ids: Mapped[list[int]] = mapped_column(JSON)
    lots: Mapped[list[int]] = mapped_column(JSON)  # 24; purchase positive, sale negative
    min_price: Mapped[float]
    max_price: Mapped[float]
    version_before: Mapped[int | None]  # what the market held before
    market_version: Mapped[int | None]
    error: Mapped[str | None] = mapped_column(String(64))
    message: Mapped[str | None] = mapped_column(String(500))  # the market's own words


class OfferResult(OwnedRecord):
    """One version of what the market matched for a participant in an hour. Exactly one version of
    an hour is current."""

    __tablename__ = "offer_result"
    __table_args__ = (
        UniqueConstraint("party_id", "hour", "version"),
        Index(
            "ix_offer_result_current",
            "party_id",
            "hour",
            unique=True,
            sqlite_where=text("current"),
            postgresql_where=text("current"),
        ),
    )

    party_id: Mapped[int] = mapped_column(ForeignKey("party.id"))
    hour: Mapped[datetime] = mapped_column(UtcDateTime)
    version: Mapped[int]
    current: Mapped[bool]
    lots: Mapped[int]  # purchase positive, sale negative
    price: Mapped[float]  # TRY/MWh, as the market says it in the result
    received_at: Mapped[datetime] = mapped_column(UtcDateTime)
