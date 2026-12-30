# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Who owns what: license owners, sites, settlement units, meters and plants."""

from datetime import date
from enum import StrEnum

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from gridowl.core.db import str_enum
from gridowl.core.records import OwnedRecord


class Direction(StrEnum):
    CONSUMPTION = "consumption"
    GENERATION = "generation"


class ReadingSource(StrEnum):
    EXCEL = "excel"
    ARIL = "aril"


class Technology(StrEnum):
    HYDRO = "hydro"
    SOLAR = "solar"


class LicenseType(StrEnum):
    LICENSED = "licensed"
    UNLICENSED = "unlicensed"


class Party(OwnedRecord):
    """A legal entity: a license owner, or a participant that acts for others (aggregator)."""

    __tablename__ = "party"
    __table_args__ = (UniqueConstraint("organization_id", "name"),)

    name: Mapped[str] = mapped_column(String(200))
    code: Mapped[str | None] = mapped_column(String(32))  # EIC of the participant


class Site(OwnedRecord):
    """A place; weather is fetched for its coordinates."""

    __tablename__ = "site"
    __table_args__ = (UniqueConstraint("organization_id", "name"),)

    name: Mapped[str] = mapped_column(String(200))
    latitude: Mapped[float]
    longitude: Mapped[float]


class SettlementUnit(OwnedRecord):
    """UEVÇB: the unit that is offered, scheduled and settled."""

    __tablename__ = "settlement_unit"
    __table_args__ = (UniqueConstraint("organization_id", "name"),)

    name: Mapped[str] = mapped_column(String(200))
    code: Mapped[str | None] = mapped_column(String(32))  # EIC of the unit
    direction: Mapped[Direction] = mapped_column(str_enum(Direction))
    party_id: Mapped[int] = mapped_column(ForeignKey("party.id"))


class PortfolioMembership(OwnedRecord):
    """From when until when another participant acts in the market for a unit."""

    __tablename__ = "portfolio_membership"

    settlement_unit_id: Mapped[int] = mapped_column(ForeignKey("settlement_unit.id"), index=True)
    acting_party_id: Mapped[int] = mapped_column(ForeignKey("party.id"))
    valid_from: Mapped[date]
    valid_to: Mapped[date | None]  # last day; None: still valid


class Meter(OwnedRecord):
    __tablename__ = "meter"
    __table_args__ = (UniqueConstraint("organization_id", "external_id"),)

    name: Mapped[str] = mapped_column(String(200))
    external_id: Mapped[str] = mapped_column(String(64))  # id in the metering portal
    serial: Mapped[str | None] = mapped_column(String(64))
    kind: Mapped[Direction] = mapped_column(str_enum(Direction))
    source: Mapped[ReadingSource] = mapped_column(str_enum(ReadingSource))
    multiplier: Mapped[float] = mapped_column(default=1.0)
    site_id: Mapped[int | None] = mapped_column(ForeignKey("site.id"))
    settlement_unit_id: Mapped[int | None] = mapped_column(ForeignKey("settlement_unit.id"))
    active: Mapped[bool] = mapped_column(default=True)


class Plant(OwnedRecord):
    __tablename__ = "plant"
    __table_args__ = (UniqueConstraint("organization_id", "name"),)

    name: Mapped[str] = mapped_column(String(200))
    technology: Mapped[Technology] = mapped_column(str_enum(Technology))
    license_type: Mapped[LicenseType] = mapped_column(str_enum(LicenseType))
    installed_mw: Mapped[float]
    meter_id: Mapped[int | None] = mapped_column(ForeignKey("meter.id"))
    settlement_unit_id: Mapped[int | None] = mapped_column(ForeignKey("settlement_unit.id"))
    # KGÜP and EAK for this plant (D-015)
    schedule_notification: Mapped[bool]
