# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Gateways on site and the raw values they deliver (docs/integrations/field-gateways.md)."""

from datetime import datetime
from enum import StrEnum
from typing import ClassVar

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from gridowl.core.db import Base, UtcDateTime, str_enum
from gridowl.core.records import OwnedRecord


class Quantity(StrEnum):
    """What a channel measures; the unit goes with it."""

    ENERGY_IN = "energy_in"  # counter, kWh withdrawn
    ENERGY_OUT = "energy_out"  # counter, kWh supplied
    REACTIVE_INDUCTIVE = "reactive_inductive"  # counter, kvarh
    REACTIVE_CAPACITIVE = "reactive_capacitive"  # counter, kvarh
    POWER = "power"  # kW, supply below zero
    VOLTAGE = "voltage"  # V
    POWER_FACTOR = "power_factor"


class Gateway(OwnedRecord):
    """A device that sends to gridowl. gridowl never calls it."""

    __tablename__ = "field_gateway"
    __table_args__ = (UniqueConstraint("organization_id", "name"),)
    audit_hidden: ClassVar[frozenset[str]] = frozenset(
        {"key_hash", "last_seen_at", "clock_off_seconds"}
    )

    name: Mapped[str] = mapped_column(String(200))
    site_id: Mapped[int] = mapped_column(ForeignKey("site.id"))
    # of the key it signs in with; None: withdrawn, nothing is taken from it
    key_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    clock_off_seconds: Mapped[float | None]  # of the last batch; above zero: it is ahead
    channels: Mapped[list["Channel"]] = relationship(order_by="Channel.tag")


class Channel(OwnedRecord):
    """One value that a gateway sends. It exists from its first arrival, and is used once a person
    said what it is; what came before that is kept."""

    __tablename__ = "field_channel"
    __table_args__ = (
        UniqueConstraint("gateway_id", "tag"),
        UniqueConstraint("meter_id", "quantity"),
        UniqueConstraint("plant_id", "quantity"),
    )
    audit_hidden: ClassVar[frozenset[str]] = frozenset({"last_at", "last_value"})

    gateway_id: Mapped[int] = mapped_column(ForeignKey("field_gateway.id"))
    tag: Mapped[str] = mapped_column(String(64))  # its name in the device
    quantity: Mapped[Quantity | None] = mapped_column(str_enum(Quantity))
    multiplier: Mapped[float] = mapped_column(default=1.0)  # of the sent value
    meter_id: Mapped[int | None] = mapped_column(ForeignKey("meter.id"))
    plant_id: Mapped[int | None] = mapped_column(ForeignKey("plant.id"))
    last_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    last_value: Mapped[float | None]  # as sent


class RawValue(Base):
    """As sent. Deleted after `field_raw_days`."""

    __tablename__ = "field_value"
    __table_args__ = (Index("ix_field_value_at", "at"),)

    channel_id: Mapped[int] = mapped_column(ForeignKey("field_channel.id"), primary_key=True)
    at: Mapped[datetime] = mapped_column(UtcDateTime, primary_key=True)
    value: Mapped[float]
    # False: the clock of the device was wrong, so the time is not to be relied on
    timed: Mapped[bool]
