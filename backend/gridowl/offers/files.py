# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The files a person uploads to the market screens, made from an approved offer.

The layout of the hourly offer is ASSUMED: no template of the screen has been seen yet. It is
written down here and nowhere else, so a real template changes one function
(docs/integrations/epias-gop.md says the same). KGÜP: connectors/tpys_files.py."""

from decimal import Decimal
from enum import StrEnum

from gridowl.connectors import tpys_files
from gridowl.core.export import XLSX, plain_name, workbook
from gridowl.metering.models import Direction, SettlementUnit
from gridowl.offers.lots import LOTS_PER_MWH
from gridowl.offers.models import Offer


class FileKind(StrEnum):
    HOURLY_OFFER = "hourly_offer"  # GÖP, Excel
    SCHEDULE = "schedule"  # KGÜP, CSV


MEDIA_TYPES = {FileKind.HOURLY_OFFER: XLSX, FileKind.SCHEDULE: "text/csv; charset=utf-8"}


def _periods(offer: Offer) -> list[tuple[str, int]]:
    """The market day in local time: 00:00-01:00 is the first of the 24 periods."""
    return [
        (f"{period:02d}:00-{period + 1:02d}:00", hour.lots)
        for period, hour in enumerate(offer.hours)
    ]


def hourly_offer(offer: Offer, unit: SettlementUnit) -> bytes:
    """One row per hour with the same quantity at both price levels: the offer does not depend on
    the price. Purchase is positive, sale negative."""
    sign = 1 if unit.direction is Direction.CONSUMPTION else -1
    return workbook(
        "Saatlik Teklif",
        [
            "Teslim Günü",
            "Saat",
            "Fiyat 1 (TL/MWh)",
            "Miktar 1 (Lot)",
            "Fiyat 2 (TL/MWh)",
            "Miktar 2 (Lot)",
        ],
        [
            [
                offer.day.isoformat(),
                period,
                offer.min_price,
                sign * lots,
                offer.max_price,
                sign * lots,
            ]
            for period, lots in _periods(offer)
        ],
    )


def mean_power(offer: Offer, unit: SettlementUnit) -> list[Decimal]:
    """MW of each hour; production is positive, consumption negative."""
    sign = -1 if unit.direction is Direction.CONSUMPTION else 1
    return [Decimal(sign * hour.lots) / LOTS_PER_MWH for hour in offer.hours]


def schedule(offer: Offer, unit: SettlementUnit) -> bytes:
    return tpys_files.schedule(offer.day, unit.code or "", mean_power(offer, unit))


def file_name(kind: FileKind, offer: Offer, unit: SettlementUnit) -> str:
    start, end = {
        FileKind.HOURLY_OFFER: ("GOP", "xlsx"),
        FileKind.SCHEDULE: ("KGUP", "csv"),
    }[kind]
    name = plain_name(unit.name) or str(unit.id)
    return f"{start}_{offer.day.isoformat()}_{name}_v{offer.version}.{end}"
