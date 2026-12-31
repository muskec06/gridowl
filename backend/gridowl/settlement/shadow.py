# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Two offers held against the same metering and prices: the one really given, and gridowl's.

Each hour is settled as if the unit stood alone, by the rule of the imbalance page. gridowl's offer
is the approved version; where nobody approved one, the forecast issued last before the market
closed stands in, so that nothing counts that was not known then.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import StrEnum

from sqlalchemy.orm import Session

from gridowl.core.export import Cell, Sheet, plain_name, sheets
from gridowl.core.models import Locale
from gridowl.core.time import MARKET_TZ, day_hours, next_month
from gridowl.forecast import service as forecast
from gridowl.market import service as market
from gridowl.metering import service as metering
from gridowl.metering.models import Direction, SettlementUnit
from gridowl.offers import service as offers
from gridowl.schedules import service as schedules
from gridowl.settlement import imbalance

DAY = timedelta(days=1)
GATE = time(12, 30)  # of the day before, when the market closes (epias-gop.md)


class Source(StrEnum):
    APPROVED = "approved"
    FORECAST = "forecast"


@dataclass(frozen=True)
class Hour:
    """Energy without a sign: what the unit uses or makes, and what was offered of it."""

    hour: datetime
    metered_mwh: float | None
    given_mwh: float | None
    ours_mwh: float | None
    given_cost: float | None  # TRY, against having offered the metered energy
    ours_cost: float | None
    provisional: bool

    @property
    def compared(self) -> bool:
        return None not in (self.metered_mwh, self.given_mwh, self.ours_mwh)


@dataclass(frozen=True)
class Side:
    """Of one offer, over the compared hours."""

    offered_mwh: float
    error_mwh: float  # sum of the differences without their signs
    cost: float | None  # None while a price is missing


@dataclass(frozen=True)
class Day:
    day: date
    source: Source | None  # None: gridowl has no offer of the day
    given: bool
    hours: list[Hour]

    @property
    def compared(self) -> list[Hour]:
        return [hour for hour in self.hours if hour.compared]

    @property
    def metered_mwh(self) -> float:
        return sum(hour.metered_mwh or 0.0 for hour in self.compared)

    def side(self, ours: bool) -> Side:
        rows = self.compared
        offered = [(h.ours_mwh if ours else h.given_mwh) or 0.0 for h in rows]
        costs = [h.ours_cost if ours else h.given_cost for h in rows]
        known = [cost for cost in costs if cost is not None]
        return Side(
            offered_mwh=sum(offered),
            error_mwh=sum(
                abs(mwh - (h.metered_mwh or 0.0)) for h, mwh in zip(rows, offered, strict=True)
            ),
            cost=sum(known) if len(known) == len(rows) else None,
        )

    @property
    def saved(self) -> float | None:
        """TRY that gridowl's offer would have cost less; below zero, more."""
        given, ours = self.side(ours=False).cost, self.side(ours=True).cost
        return given - ours if given is not None and ours is not None and self.compared else None


def _ours(session: Session, unit: SettlementUnit, day: date) -> tuple[list[float], Source] | None:
    if offer := offers.approved(session, unit, day):
        return [offers.to_mwh(hour.lots) for hour in offer.hours], Source.APPROVED
    if unit.direction is not Direction.CONSUMPTION:
        return None
    gate = datetime.combine(day - DAY, GATE, tzinfo=MARKET_TZ)
    for run in forecast.runs_of(session, unit, day):  # newest first
        if run.issued_at <= gate:
            mwh = [offers.to_mwh(offers.to_lots(value.mwh)) for value in run.values]
            return mwh, Source.FORECAST
    return None


def of_month(session: Session, unit: SettlementUnit, month: date, last: date) -> list[Day]:
    """The days of the month up to the last one."""
    end = min(last, next_month(month) - DAY)
    given = offers.given_lots(session, unit, month, end)
    sign = 1.0 if unit.direction is Direction.CONSUMPTION else -1.0  # a purchase is positive
    rules = market.rules(session)
    energy: dict[int, dict[datetime, imbalance.Metered]] = {}
    found: list[Day] = []
    for n in range((end - month).days + 1):
        day = month + n * DAY
        party_id = metering.acting_party_id(session, unit, day)
        if party_id not in energy:
            energy[party_id] = imbalance.metered_of(session, party_id, unit, month, end)
        said = _ours(session, unit, day)
        ours = said[0] if said else None
        lots = given.get(day)
        moved = schedules.instructed(session, unit, day)
        rows: list[Hour] = []
        for i, public in enumerate(market.hours(session, day_hours(day))):
            metered = energy[party_id].get(public.hour)
            theirs = offers.to_mwh(lots[i]) if lots else None
            own = ours[i] if ours else None
            costs = [
                imbalance.settle(
                    public, None if mwh is None else sign * mwh, metered, moved[i], rules
                ).cost
                for mwh in (theirs, own)
            ]
            rows.append(
                Hour(
                    hour=public.hour,
                    # an instruction is no error of the offer
                    metered_mwh=-sign * (metered.mwh - moved[i]) if metered else None,
                    given_mwh=theirs,
                    ours_mwh=own,
                    given_cost=costs[0],
                    ours_cost=costs[1],
                    provisional=bool(metered and metered.filled)
                    or (public.ptf is not None and not public.ptf_final),
                )
            )
        found.append(Day(day, said[1] if said else None, lots is not None, rows))
    return found


_WORDS: dict[Locale, dict[str, str]] = {
    Locale.TR: {
        "file": "teklif_karsilastirma",
        "days": "Günler",
        "hours": "Saatler",
        "day": "Gün",
        "hour": "Saat",
        "compared": "Karşılaştırılan saat",
        "metered": "Ölçülen (MWh)",
        "given": "Verilen teklif (MWh)",
        "ours": "gridowl teklifi (MWh)",
        "given_error": "Verilen teklifin sapması (MWh)",
        "ours_error": "gridowl teklifinin sapması (MWh)",
        "given_cost": "Verilen teklifin maliyeti (TRY)",
        "ours_cost": "gridowl teklifinin maliyeti (TRY)",
        "saved": "gridowl farkı (TRY; ucuz +, pahalı −)",
        "source": "gridowl teklifi",
        "approved": "onaylı",
        "forecast": "kapanıştan önceki tahmin",
    },
    Locale.EN: {
        "file": "offer_comparison",
        "days": "Days",
        "hours": "Hours",
        "day": "Day",
        "hour": "Hour",
        "compared": "Hours compared",
        "metered": "Metered (MWh)",
        "given": "Offer given (MWh)",
        "ours": "gridowl's offer (MWh)",
        "given_error": "Error of the offer given (MWh)",
        "ours_error": "Error of gridowl's offer (MWh)",
        "given_cost": "Cost of the offer given (TRY)",
        "ours_cost": "Cost of gridowl's offer (TRY)",
        "saved": "Difference with gridowl (TRY; cheaper +, dearer −)",
        "source": "gridowl's offer",
        "approved": "approved",
        "forecast": "forecast before the market closed",
    },
}


def excel(days: list[Day], unit: str, month: date, locale: Locale) -> tuple[str, bytes]:
    """Name and content."""
    say = _WORDS[locale]
    lines: list[list[Cell]] = []
    for row in days:
        if not row.compared:
            continue
        given, ours = row.side(ours=False), row.side(ours=True)
        lines.append(
            [
                row.day.isoformat(),
                say[row.source.value] if row.source else None,
                len(row.compared),
                row.metered_mwh,
                given.offered_mwh,
                ours.offered_mwh,
                given.error_mwh,
                ours.error_mwh,
                given.cost,
                ours.cost,
                row.saved,
            ]
        )
    head = [
        say[name]
        for name in (
            "day",
            "source",
            "compared",
            "metered",
            "given",
            "ours",
            "given_error",
            "ours_error",
            "given_cost",
            "ours_cost",
            "saved",
        )
    ]
    hours: list[list[Cell]] = [
        [
            row.day.isoformat(),
            f"{hour.hour.astimezone(MARKET_TZ):%H:%M}",
            hour.metered_mwh,
            hour.given_mwh,
            hour.ours_mwh,
            hour.given_cost,
            hour.ours_cost,
        ]
        for row in days
        for hour in row.compared
    ]
    names = ("day", "hour", "metered", "given", "ours", "given_cost", "ours_cost")
    content = sheets(
        Sheet(say["days"], head, lines), Sheet(say["hours"], [say[n] for n in names], hours)
    )
    return f"{say['file']}_{month:%Y-%m}_{plain_name(unit)}.xlsx", content
