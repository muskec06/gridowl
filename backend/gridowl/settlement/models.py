# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""What the settlement system approved, in every version."""

from datetime import date, datetime
from typing import Any

from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from gridowl.core.db import Base, UtcDateTime
from gridowl.core.records import OwnedRecord


class Settlement(OwnedRecord):
    """One published settlement of a month. The one with the latest version, and of that the
    latest publication, counts; the others stay."""

    __tablename__ = "settlement"
    __table_args__ = (UniqueConstraint("party_id", "period", "version", "published_at"),)

    party_id: Mapped[int] = mapped_column(ForeignKey("party.id"))
    period: Mapped[date]  # first day of the settled month
    version: Mapped[date]  # after the period: a retroactive correction
    published_at: Mapped[datetime] = mapped_column(UtcDateTime)
    received_at: Mapped[datetime] = mapped_column(UtcDateTime)


class SettledMeter(Base):
    __tablename__ = "settled_meter"
    __table_args__ = (UniqueConstraint("settlement_id", "code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    settlement_id: Mapped[int] = mapped_column(ForeignKey("settlement.id"))
    code: Mapped[str] = mapped_column(String(32))  # EIC; the meter may be unknown here
    read: Mapped[bool]


class SettledReading(Base):
    __tablename__ = "settled_reading"

    settled_meter_id: Mapped[int] = mapped_column(ForeignKey("settled_meter.id"), primary_key=True)
    hour: Mapped[datetime] = mapped_column(UtcDateTime, primary_key=True)
    consumption_mwh: Mapped[float]
    generation_mwh: Mapped[float]
    # with the share of the transmission losses
    settled_consumption_mwh: Mapped[float]
    settled_generation_mwh: Mapped[float]


class SettledImbalance(Base):
    """An hour of the settlement's detail for the participant; signs as in `SettledHour`."""

    __tablename__ = "settled_imbalance"

    settlement_id: Mapped[int] = mapped_column(ForeignKey("settlement.id"), primary_key=True)
    hour: Mapped[datetime] = mapped_column(UtcDateTime, primary_key=True)
    matched_mwh: Mapped[float]
    matched_amount: Mapped[float]  # TRY
    metered_mwh: Mapped[float]
    imbalance_mwh: Mapped[float]
    imbalance_amount: Mapped[float]  # TRY


class SettlementInvoice(OwnedRecord):
    """An invoice between the market operator and the participant."""

    __tablename__ = "settlement_invoice"
    __table_args__ = (UniqueConstraint("party_id", "number"),)

    party_id: Mapped[int] = mapped_column(ForeignKey("party.id"))
    number: Mapped[str] = mapped_column(String(64))
    period: Mapped[date]
    version: Mapped[date]
    issued_on: Mapped[date]
    due_on: Mapped[date]
    paid: Mapped[bool]
    total: Mapped[float]  # TRY with VAT; to receive is positive
    items: Mapped[list[dict[str, Any]]] = mapped_column(JSON)  # as `InvoiceItem`


class CollateralState(OwnedRecord):
    """Collateral of the participant; a new row when something changed, the last one counts."""

    __tablename__ = "collateral_state"

    party_id: Mapped[int] = mapped_column(ForeignKey("party.id"), index=True)
    required: Mapped[float]  # TRY
    posted: Mapped[float]
    complete_by: Mapped[datetime | None] = mapped_column(UtcDateTime)
    since: Mapped[datetime] = mapped_column(UtcDateTime)  # first seen like this
    checked_at: Mapped[datetime] = mapped_column(UtcDateTime)

    @property
    def missing(self) -> float:
        return max(0.0, self.required - self.posted)
