# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The files a person uploads to the market screens, made from an approved offer.

Both layouts are ASSUMED: no template of the screens has been seen yet. Each is written down here
and nowhere else, so a real template changes one function (docs/integrations/epias-gop.md and
tpys-dgp.md say the same)."""

import csv
import io
import unicodedata
from decimal import Decimal
from enum import StrEnum

from gridowl.core.export import XLSX, workbook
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


def schedule(offer: Offer, unit: SettlementUnit) -> bytes:
    """One row per hour in MW, the mean power of the hour. Production is positive, consumption
    negative. Semicolons, decimal comma and the byte order mark are what a Turkish Excel writes."""
    sign = -1 if unit.direction is Direction.CONSUMPTION else 1
    text = io.StringIO()
    rows = csv.writer(text, delimiter=";", lineterminator="\r\n")
    rows.writerow(["Tarih", "Saat", "UEVÇB EIC", "KGÜP (MW)"])
    for period, lots in _periods(offer):
        megawatts = Decimal(sign * lots) / LOTS_PER_MWH
        rows.writerow(
            [f"{offer.day:%d.%m.%Y}", period, unit.code, f"{megawatts:.1f}".replace(".", ",")]
        )
    return text.getvalue().encode("utf-8-sig")


def _plain(name: str) -> str:
    """A unit's name in letters every system can store."""
    ascii_name = (
        unicodedata.normalize("NFKD", name.replace("ı", "i")).encode("ascii", "ignore").decode()
    )
    return "-".join("".join(c if c.isalnum() else " " for c in ascii_name).split())


def file_name(kind: FileKind, offer: Offer, unit: SettlementUnit) -> str:
    start, end = {
        FileKind.HOURLY_OFFER: ("GOP", "xlsx"),
        FileKind.SCHEDULE: ("KGUP", "csv"),
    }[kind]
    name = _plain(unit.name) or str(unit.id)
    return f"{start}_{offer.day.isoformat()}_{name}_v{offer.version}.{end}"
