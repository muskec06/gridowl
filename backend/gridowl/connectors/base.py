# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Interfaces of the external systems. A real client and its simulator twin implement the same one.

Times are aware UTC datetimes and mark the start of an hour; ranges are start <= hour < end.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Protocol


class ConnectorError(Exception):
    """The external system could not be used. The user interface explains the code."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(detail or code)
        self.code = code


UNREACHABLE = "connector_unreachable"  # no answer, or a server error after retries
LOGIN_REFUSED = "connector_login"
REFUSED = "connector_refused"  # the system understood the request and said no
BAD_ANSWER = "connector_answer"  # an answer that does not follow the documented format
HOST_NOT_ALLOWED = "connector_host"
# a request that changes something got no usable answer: nobody knows whether it was done
UNKNOWN_OUTCOME = "connector_unknown"
PREPARE_ONLY = "connector_prepare_only"  # the connection may read, but not send


class WriteMode(StrEnum):
    """How a connector that writes to a market system may act. `auto` is set by the owner only."""

    PREPARE = "prepare"  # produce the file or table, send nothing
    APPROVE = "approve"  # send after a person confirms
    AUTO = "auto"


class ReadingQuality(StrEnum):
    MEASURED = "measured"
    ESTIMATED = "estimated"


@dataclass(frozen=True)
class RemoteMeter:
    """A meter as the metering portal lists it."""

    external_id: str
    title: str
    serial: str
    is_plant: bool
    last_reading_at: datetime | None


@dataclass(frozen=True)
class MeterReading:
    start: datetime
    consumption_mwh: float
    generation_mwh: float
    quality: ReadingQuality


# names and units as in Open-Meteo: °C, %, km/h, W/m², mm
WEATHER_VARIABLES = (
    "temperature_2m",
    "apparent_temperature",
    "relative_humidity_2m",
    "dew_point_2m",
    "wind_speed_10m",
    "shortwave_radiation",
    "cloud_cover",
    "precipitation",
)


@dataclass(frozen=True)
class WeatherHour:
    """One hour of weather; `values` has every variable of WEATHER_VARIABLES."""

    start: datetime
    values: dict[str, float | None]


@dataclass(frozen=True)
class MarketPrice:
    start: datetime
    value: float  # TRY/MWh
    final: bool = True  # False: published, but still open to objections


class SystemDirection(StrEnum):
    """What the whole system had too much or too little of in an hour."""

    DEFICIT = "deficit"
    BALANCED = "balanced"
    SURPLUS = "surplus"


@dataclass(frozen=True)
class DirectionHour:
    start: datetime
    direction: SystemDirection


class ParticipantRole(StrEnum):
    GENERATOR = "generator"
    WHOLESALE = "wholesale"
    RETAIL = "retail"


@dataclass(frozen=True)
class Participant:
    """In whose name a message goes to the system operator."""

    code: str  # EIC
    role: ParticipantRole


class Shortfall(StrEnum):
    """Why a unit cannot give its installed power (EAK)."""

    SOURCE = "source"  # not enough water, sun, fuel
    CLIMATE = "climate"
    OWN_USE = "own_use"
    FORCE_MAJEURE = "force_majeure"
    EXTERNAL = "external"
    SAFETY = "safety"


@dataclass(frozen=True)
class AvailableHour:
    megawatts: Decimal
    lacking: Mapping[Shortfall, Decimal] = field(default_factory=dict[Shortfall, Decimal])


@dataclass(frozen=True)
class Message:
    """A plain-text message to one person."""

    to: str
    subject: str
    text: str


class Notifier(Protocol):
    def send(self, message: Message) -> None:
        """Returns once the message was taken over for delivery."""
        ...


class MeterSource(Protocol):
    def meters(self) -> list[RemoteMeter]: ...

    def readings(self, external_id: str, start: datetime, end: datetime) -> list[MeterReading]:
        """Hours that have arrived; an hour the portal does not have yet is left out."""
        ...


class WeatherSource(Protocol):
    def forecast(self, latitude: float, longitude: float, days: int) -> list[WeatherHour]:
        """The newest forecast, from today (UTC) on."""
        ...

    def archive(
        self, latitude: float, longitude: float, first: date, last: date
    ) -> list[WeatherHour]:
        """What happened on market days; hours not published yet are left out."""
        ...


class MarketData(Protocol):
    """Market days first..last, both included; hours not published yet are left out."""

    def day_ahead_prices(self, first: date, last: date) -> list[MarketPrice]:
        """PTF; for the last day the provisional price where the final one is not out."""
        ...

    def system_marginal_prices(self, first: date, last: date) -> list[MarketPrice]:
        """SMF."""
        ...

    def system_directions(self, first: date, last: date) -> list[DirectionHour]: ...


@dataclass(frozen=True)
class OfferPoint:
    """The quantity wanted at a price; purchases are positive, sales negative."""

    price: float  # TRY/MWh
    lots: int


@dataclass(frozen=True)
class OfferPeriod:
    """Period 1..24 of the delivery day, points from the lowest price to the highest."""

    period: int
    points: tuple[OfferPoint, ...]


@dataclass(frozen=True)
class MarketOffer:
    """An hourly offer as the market holds it."""

    day: date
    version: int
    changed_at: datetime | None
    periods: tuple[OfferPeriod, ...]


@dataclass(frozen=True)
class PriceLimits:
    minimum: float
    maximum: float


@dataclass(frozen=True)
class TradingLimit:
    """The most that may be offered on a day, in lots."""

    buy: int
    sell: int


@dataclass(frozen=True)
class MatchedHour:
    """What the market made of the hourly offer; purchases positive, sales negative."""

    period: int  # 1..24
    lots: int
    price: float  # day-ahead price, TRY/MWh


class OfferGateway(Protocol):
    """The day-ahead market in the name of one participant."""

    def is_open(self, day: date) -> bool:
        """Whether an offer for the delivery day is taken now."""
        ...

    def price_limits(self, day: date) -> PriceLimits: ...

    def trading_limit(self, day: date) -> TradingLimit | None: ...

    def offer(self, day: date) -> MarketOffer | None:
        """The hourly offer that counts."""
        ...

    def history(self, day: date) -> list[MarketOffer]:
        """Every version, newest first."""
        ...

    def results(self, day: date) -> list[MatchedHour]:
        """In order of the hours; empty until the market has them."""
        ...

    def send_offer(
        self, day: date, periods: Sequence[OfferPeriod], transaction: str
    ) -> MarketOffer:
        """Makes a new version, which takes the place of the former one, and returns what the
        market says it holds. Never tried twice; UNKNOWN_OUTCOME means: look before you do
        anything. The caller chooses the transaction id and writes it down first."""
        ...


class Regulation(StrEnum):
    UP = "up"  # YAL
    DOWN = "down"  # YAT


@dataclass(frozen=True)
class Instruction:
    """The system operator asks a unit to leave its schedule for a while."""

    number: str
    unit_code: str  # EIC
    regulation: Regulation
    start: datetime
    end: datetime
    megawatts: Decimal  # the change, always positive


@dataclass(frozen=True)
class SystemHour:
    start: datetime
    price: float  # SMF, TRY/MWh
    direction: "SystemDirection"


class ScheduleGateway(Protocol):
    """Notifications to the system operator in the name of one participant. Power is the mean of an
    hour in MW, always 24 values; production is positive, consumption negative. Neither write is
    tried twice; UNKNOWN_OUTCOME means: read before you do anything."""

    def schedules(self, day: date) -> dict[str, tuple[Decimal, ...]]:
        """The stored KGÜP by EIC of the unit; units without one are left out."""
        ...

    def availabilities(self, day: date) -> dict[str, tuple[Decimal, ...]]:
        """The stored EAK by EIC of the unit; units without one are left out."""
        ...

    def send_schedules(
        self, day: date, sender: Participant, units: Mapping[str, Sequence[Decimal]]
    ) -> None:
        """KGÜP by EIC of the unit. Takes the place of what is stored for these units."""
        ...

    def send_availability(
        self,
        day: date,
        unit_number: int,
        hours: Sequence[AvailableHour],
        explanation: str | None = None,
    ) -> None:
        """EAK of the unit with this number. After the window has closed the stored one can still
        be changed, with an explanation."""
        ...

    def instructions(self, day: date) -> list[Instruction]:
        """Those that begin on the day, to all units of the participant."""
        ...

    def system_hours(self, day: date) -> list[SystemHour]:
        """Hours without a published value are left out."""
        ...


@dataclass(frozen=True)
class SettlementVersion:
    """One settlement of an invoice period. A later version is a retroactive correction (GDDK)."""

    period: date  # first day of the month that is settled
    version: date  # first day of the month in whose settlement it was made
    published_at: datetime


@dataclass(frozen=True)
class ApprovedHour:
    start: datetime
    consumption_mwh: float
    generation_mwh: float
    # with the share of the transmission losses, as it is settled
    settled_consumption_mwh: float
    settled_generation_mwh: float


@dataclass(frozen=True)
class ApprovedMeter:
    code: str  # EIC
    read: bool  # False: the period is settled without readings of this meter
    hours: list[ApprovedHour]


@dataclass(frozen=True)
class SettledHour:
    """How the imbalance of the participant was settled in an hour. Energy: what comes in is
    positive (purchase, supply). Money, TRY: to receive is positive."""

    start: datetime
    matched_mwh: float  # day-ahead market
    matched_amount: float
    metered_mwh: float  # supply less withdrawal, with losses
    imbalance_mwh: float  # also holds bilateral, intraday and instructed energy
    imbalance_amount: float


@dataclass(frozen=True)
class InvoiceItem:
    """TRY; to receive is positive."""

    code: str
    name: str  # as the settlement system writes it
    amount: float
    vat: float


@dataclass(frozen=True)
class Invoice:
    number: str
    period: date  # first day of the month
    version: date  # after the period: it holds only what a correction changed
    issued_on: date
    due_on: date
    paid: bool
    items: list[InvoiceItem]

    @property
    def total(self) -> float:
        return sum(item.amount + item.vat for item in self.items)


@dataclass(frozen=True)
class Collateral:
    """TRY."""

    required: float
    posted: float
    complete_by: datetime | None  # until when a shortage has to be made up


class SettlementSource(Protocol):
    def versions(self, period: date) -> list[SettlementVersion]:
        """What was published for the month, oldest first."""
        ...

    def approved_meters(self, version: SettlementVersion) -> list[ApprovedMeter]:
        """All meters of the participant."""
        ...

    def settled_hours(self, version: SettlementVersion) -> list[SettledHour]:
        """The settlement in detail, in order of time."""
        ...

    def invoices(self, first: date, last: date) -> list[Invoice]:
        """Issued from the first to the last day, oldest first."""
        ...

    def collateral(self) -> Collateral:
        """As it is now."""
        ...
