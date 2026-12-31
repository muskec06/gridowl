# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Request and response bodies of the metering endpoints."""

from datetime import date, datetime
from typing import Annotated, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from gridowl.connectors.base import ParticipantRole
from gridowl.connectors.meter_layout import Clock, Layout, MeterFrom
from gridowl.metering.models import Direction, LicenseType, ReadingSource, Technology

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]


def _blank_to_none(value: object) -> object:
    return None if isinstance(value, str) and not value.strip() else value


Code = Annotated[
    Annotated[str, StringConstraints(strip_whitespace=True, max_length=32)] | None,
    BeforeValidator(_blank_to_none),
]


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int


class PartyIn(BaseModel):
    name: Name
    code: Code = None
    role: ParticipantRole | None = None


class PartyOut(PartyIn, Out):
    pass


class SiteIn(BaseModel):
    name: Name
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class SiteOut(SiteIn, Out):
    pass


class SettlementUnitIn(BaseModel):
    name: Name
    code: Code = None
    tpys_number: int | None = Field(default=None, ge=1, le=2_000_000_000)
    direction: Direction
    party_id: int


class SettlementUnitOut(SettlementUnitIn, Out):
    pass


class MembershipIn(BaseModel):
    settlement_unit_id: int
    acting_party_id: int
    valid_from: date
    valid_to: date | None = None


class MembershipOut(MembershipIn, Out):
    pass


class MeterIn(BaseModel):
    name: Name
    external_id: Identifier
    serial: Code = None
    code: Code = None
    kind: Direction
    source: ReadingSource
    multiplier: float = Field(default=1.0, gt=0, le=1_000_000)
    site_id: int | None = None
    settlement_unit_id: int | None = None
    connector_account_id: int | None = None
    arrival_hours: int = Field(default=3, ge=0, le=168)
    active: bool = True


class MeterOut(MeterIn, Out):
    pass


class MeterStatusOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    meter_id: int
    last_hour: datetime | None
    late: bool
    since: datetime | None


class DayRateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    day: date
    due: int
    arrived: int


class MeterRateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    meter_id: int
    days: list[DayRateOut]


class PlantIn(BaseModel):
    name: Name
    technology: Technology
    license_type: LicenseType
    installed_mw: float = Field(gt=0, le=10_000)
    meter_id: int | None = None
    settlement_unit_id: int | None = None
    schedule_notification: bool | None = None

    @model_validator(mode="after")
    def default_notification(self) -> Self:
        """Unless the owner says otherwise, only licensed plants notify schedules (D-015)."""
        if self.schedule_notification is None:
            self.schedule_notification = self.license_type is LicenseType.LICENSED
        return self


class PlantOut(PlantIn, Out):
    pass


class BucketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    start: datetime
    expected: int
    present: int
    estimated: int
    field: int
    filled: int
    complete: bool
    consumption_mwh: float | None
    generation_mwh: float | None


class PlantBucketOut(BucketOut):
    above: int  # hours with more energy than the installed power can make


class PlantStatusOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    plant_id: int
    metered: bool
    last_hour: datetime | None
    last_mwh: float | None
    late: bool
    today_mwh: float | None
    month_mwh: float | None
    stand_ins: bool
    factor: float | None
    year_ago: float | None


class FileReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    file_name: str
    layout: str | None
    problem: str | None
    problem_row: int | None
    external_id: str | None
    meter_id: int | None
    meter_name: str | None
    first: date | None
    last: date | None
    new: int
    changed: int
    unchanged: int
    not_arrived: int
    incomplete: int
    total_mwh: float


class LayoutIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    spec: Layout


class LayoutOut(LayoutIn):
    model_config = ConfigDict(from_attributes=True)

    id: int


class DraftOut(BaseModel):
    """What the program takes the workbook for; columns by index."""

    model_config = ConfigDict(from_attributes=True)

    sheet: str | None
    header_row: int
    date: int | None
    time: int | None
    consumption: int | None
    generation: int | None
    meter: int | None
    meter_from: MeterFrom
    unit: str
    minutes: int
    clock: Clock


class WorkbookOut(BaseModel):
    sheets: dict[str, list[list[str]]]  # the first rows as text
    draft: DraftOut


class ImportOut(BaseModel):
    stored: bool
    files: list[FileReportOut]


class SyncIn(BaseModel):
    first: date
    last: date


class StoreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    new: int
    changed: int
    unchanged: int
