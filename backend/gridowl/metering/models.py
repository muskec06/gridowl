# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Who owns what: license owners, sites, settlement units, meters and plants."""

from datetime import date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from gridowl.connectors.base import ParticipantRole
from gridowl.core.db import Base, UtcDateTime, str_enum
from gridowl.core.records import OwnedRecord
from gridowl.core.time import utc_now


class Direction(StrEnum):
    CONSUMPTION = "consumption"
    GENERATION = "generation"


class ReadingSource(StrEnum):
    EXCEL = "excel"
    ARIL = "aril"


class Quality(StrEnum):
    MEASURED = "measured"
    ESTIMATED = "estimated"  # the distribution company's own estimate
    FIELD = "field"  # counted by a gateway on site, until the reading arrives (D-101)
    FILLED = "filled"  # gridowl's stand-in until the reading arrives (D-010)
    MISSING = "missing"  # nothing arrived and nothing to fill from

    @property
    def is_real(self) -> bool:
        return self in (Quality.MEASURED, Quality.ESTIMATED)

    @property
    def rank(self) -> int:
        """A value never gives way to one of a lower rank."""
        return 2 if self.is_real else int(self is Quality.FIELD)


# used until the reading of the distribution company is there
STAND_INS = (Quality.FIELD, Quality.FILLED)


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
    role: Mapped[ParticipantRole | None] = mapped_column(str_enum(ParticipantRole))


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
    tpys_number: Mapped[int | None]  # its id in TPYS, which the EAK message uses
    direction: Mapped[Direction] = mapped_column(str_enum(Direction))
    party_id: Mapped[int] = mapped_column(ForeignKey("party.id"))


class PortfolioMembership(OwnedRecord):
    """From when until when another participant acts in the market for a unit."""

    __tablename__ = "portfolio_membership"

    settlement_unit_id: Mapped[int] = mapped_column(ForeignKey("settlement_unit.id"), index=True)
    acting_party_id: Mapped[int] = mapped_column(ForeignKey("party.id"))
    valid_from: Mapped[date]
    valid_to: Mapped[date | None]  # last day; None: still valid


class ImportLayout(OwnedRecord):
    """How the workbooks of a portal are written, described by a person."""

    __tablename__ = "import_layout"
    __table_args__ = (UniqueConstraint("organization_id", "name"),)

    name: Mapped[str] = mapped_column(String(100))
    spec: Mapped[dict[str, Any]] = mapped_column(JSON)  # connectors/meter_layout.py, Layout


class Meter(OwnedRecord):
    __tablename__ = "meter"
    __table_args__ = (
        UniqueConstraint("organization_id", "external_id"),
        UniqueConstraint("organization_id", "code"),
    )

    name: Mapped[str] = mapped_column(String(200))
    external_id: Mapped[str] = mapped_column(String(64))  # id in the metering portal
    serial: Mapped[str | None] = mapped_column(String(64))
    code: Mapped[str | None] = mapped_column(String(32))  # EIC, its name in the settlement
    kind: Mapped[Direction] = mapped_column(str_enum(Direction))
    source: Mapped[ReadingSource] = mapped_column(str_enum(ReadingSource))
    multiplier: Mapped[float] = mapped_column(default=1.0)
    site_id: Mapped[int | None] = mapped_column(ForeignKey("site.id"))
    settlement_unit_id: Mapped[int | None] = mapped_column(ForeignKey("settlement_unit.id"))
    # a reading is late when it has not arrived this long after its hour
    arrival_hours: Mapped[int] = mapped_column(default=3, server_default="3")
    # portal account that delivers the readings; None for file imports
    connector_account_id: Mapped[int | None] = mapped_column(ForeignKey("connector_account.id"))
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


class MeterReading(Base):
    """One version of one meter hour. Exactly one version of an hour is current."""

    __tablename__ = "meter_reading"
    __table_args__ = (
        UniqueConstraint("meter_id", "hour", "version"),
        Index(
            "ix_meter_reading_current",
            "meter_id",
            "hour",
            unique=True,
            sqlite_where=text("current"),
            postgresql_where=text("current"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    meter_id: Mapped[int] = mapped_column(ForeignKey("meter.id"))
    hour: Mapped[datetime] = mapped_column(UtcDateTime)  # start of the hour
    version: Mapped[int]
    current: Mapped[bool]
    consumption_mwh: Mapped[float | None]
    generation_mwh: Mapped[float | None]
    quality: Mapped[Quality] = mapped_column(str_enum(Quality))
    source: Mapped[str] = mapped_column(String(32))  # excel, aril, fill, ...
    received_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)
