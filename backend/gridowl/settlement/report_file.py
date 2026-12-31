# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The monthly report as an Excel file in the reader's language."""

from datetime import date

from gridowl.core.export import Cell, Sheet, plain_name, sheets
from gridowl.core.models import Locale
from gridowl.core.time import MARKET_TZ, market_day_period
from gridowl.metering.models import Direction
from gridowl.settlement.report import Reason, Report, Totals

_WORDS: dict[Locale, dict[str, str]] = {
    Locale.TR: {
        "file": "rapor",
        "summary": "Özet",
        "units": "Birimler",
        "hours": "Saatler",
        "item": "Kalem",
        "unit": "Birim",
        "computed": "Hesaplanan",
        "settled": "Uzlaştırma (EPYS)",
        "difference": "Fark",
        "participant": "Katılımcı",
        "month": "Ay",
        "hours_counted": "Hesaba giren saat",
        "bought": "Alış",
        "sold": "Satış",
        "trade": "Gün öncesi tutarı (alınacak +, ödenecek −)",
        "metered": "Ölçülen (veriş +, çekiş −)",
        "shortage": "Eksik",
        "surplus": "Fazla",
        "imbalance": "Dengesizlik (fazla +, eksik −)",
        "amount": "Dengesizlik tutarı (alınacak +, ödenecek −)",
        "result": "Toplam (alınacak +, ödenecek −)",
        "cost": "Kusursuz tahmine göre maliyet",
        "deviation": "KÜPST, toplama dahil değil (ödenecek −)",
        "outside": "KÜPST: tolerans dışı enerji",
        "by_trade": "Fark: eşleşen miktar",
        "by_metered": "Fark: sayaç verisi",
        "by_other": "Fark: burada bilinmeyen enerji",
        "by_price": "Fark: fiyat",
        "by_hours": "Fark: yalnız birinde olan saatler",
        "name": "Uzlaştırma birimi",
        "direction": "Yön",
        "consumption": "Tüketim",
        "generation": "Üretim",
        "with_energy": "Okuması olan saat",
        "expected": "Beklenen saat",
        "energy": "Enerji",
        "offered": "Onaylı teklif",
        "offered_days": "Teklifli gün",
        "mape": "Tahmin hatası (%)",
        "bias": "Tahmin sapması (%)",
        "day": "Gün",
        "hour": "Saat",
        "matched": "Eşleşen",
        "instructed": "Talimat",
        "price": "Dengesizlik fiyatı",
        "note": "Not",
        "provisional": "geçici",
        "hour_unit": "saat",
        "day_unit": "gün",
        Reason.RUNNING: "Ayın kalan günü",
        Reason.NO_POSITION: "Eşleşme sonucu ya da onaylı teklif yok",
        Reason.FROM_OFFERS: "Sonuç yerine onaylı teklif",
        Reason.NO_READING: "Okuması eksik",
        Reason.NO_PRICE: "PTF ya da SMF yok",
        Reason.FILLED: "Doldurulmuş okuma",
        Reason.PROVISIONAL_PRICE: "Kesinleşmemiş PTF",
        Reason.NOT_APPROVED: "Onaylı enerji yerine kendi okuması",
    },
    Locale.EN: {
        "file": "report",
        "summary": "Summary",
        "units": "Units",
        "hours": "Hours",
        "item": "Item",
        "unit": "Unit",
        "computed": "Computed",
        "settled": "Settlement (EPYS)",
        "difference": "Difference",
        "participant": "Participant",
        "month": "Month",
        "hours_counted": "Hours counted",
        "bought": "Purchase",
        "sold": "Sale",
        "trade": "Day-ahead amount (to receive +, to pay −)",
        "metered": "Measured (supply +, withdrawal −)",
        "shortage": "Shortage",
        "surplus": "Surplus",
        "imbalance": "Imbalance (surplus +, shortage −)",
        "amount": "Imbalance amount (to receive +, to pay −)",
        "result": "Total (to receive +, to pay −)",
        "cost": "Cost against a perfect forecast",
        "deviation": "KÜPST, not in the total (to pay −)",
        "outside": "KÜPST: energy outside the tolerance",
        "by_trade": "Difference: traded energy",
        "by_metered": "Difference: meter data",
        "by_other": "Difference: energy not known here",
        "by_price": "Difference: price",
        "by_hours": "Difference: hours only one of them has",
        "name": "Settlement unit",
        "direction": "Direction",
        "consumption": "Consumption",
        "generation": "Generation",
        "with_energy": "Hours with readings",
        "expected": "Hours expected",
        "energy": "Energy",
        "offered": "Approved offers",
        "offered_days": "Days with an offer",
        "mape": "Forecast error (%)",
        "bias": "Forecast bias (%)",
        "day": "Day",
        "hour": "Hour",
        "matched": "Traded",
        "instructed": "Instructed",
        "price": "Imbalance price",
        "note": "Note",
        "provisional": "provisional",
        "hour_unit": "hours",
        "day_unit": "days",
        Reason.RUNNING: "Days of the month still to come",
        Reason.NO_POSITION: "No matching result or approved offer",
        Reason.FROM_OFFERS: "Approved offers instead of a result",
        Reason.NO_READING: "Readings missing",
        Reason.NO_PRICE: "No PTF or SMF",
        Reason.FILLED: "Filled readings",
        Reason.PROVISIONAL_PRICE: "PTF not final",
        Reason.NOT_APPROVED: "Own readings instead of approved energy",
    },
}


def _summary(report: Report, party: str, period: date, say: dict[str, str]) -> Sheet:
    def values(totals: Totals) -> list[tuple[str, str, float]]:
        return [
            ("hours_counted", say["hour_unit"], totals.hours),
            ("bought", "MWh", totals.bought_mwh),
            ("sold", "MWh", totals.sold_mwh),
            ("metered", "MWh", totals.metered_mwh),
            ("shortage", "MWh", totals.shortage_mwh),
            ("surplus", "MWh", totals.surplus_mwh),
            ("trade", "TRY", totals.trade_amount),
            ("amount", "TRY", totals.imbalance_amount),
            ("result", "TRY", totals.result),
        ]

    settled = report.settled
    rows: list[list[Cell]] = [
        [say["participant"], None, party, None, None],
        [say["month"], None, f"{period:%Y-%m}", None, None],
    ]
    other = [value for _, _, value in values(settled.totals)] if settled else None
    for i, (name, unit, value) in enumerate(values(report.totals)):
        theirs = other[i] if other else None
        gap = None if theirs is None else theirs - value
        rows.append([say[name], unit, value, theirs, gap])
    rows.append([say["cost"], "TRY", report.cost, None, None])
    if charge := report.deviation:
        gap = None
        if charge.invoiced is not None and charge.amount is not None:
            gap = charge.invoiced - charge.amount
        rows.append([say["outside"], "MWh", charge.outside_mwh, None, None])
        rows.append([say["deviation"], "TRY", charge.amount, charge.invoiced, gap])
    if settled:
        parts = settled.parts
        for name, value in (
            ("by_trade", parts.trade),
            ("by_metered", parts.metered),
            ("by_other", parts.other),
            ("by_price", parts.price),
            ("by_hours", parts.hours),
        ):
            rows.append([say[name], "TRY", None, None, value])
    for reason, count in report.reasons.items():
        unit = "day_unit" if reason is Reason.RUNNING else "hour_unit"
        rows.append([say[reason], say[unit], count, None, None])
    head = [say[name] for name in ("item", "unit", "computed", "settled", "difference")]
    return Sheet(say["summary"], head, rows)


def _units(report: Report, say: dict[str, str]) -> Sheet:
    names = ("name", "direction", "energy", "with_energy", "expected", "offered", "offered_days")
    head = [say[name] for name in (*names, "mape", "bias")]
    head[2] += " (MWh)"
    head[5] += " (MWh)"
    return Sheet(
        say["units"],
        head,
        [
            [
                unit.name,
                say["consumption" if unit.direction is Direction.CONSUMPTION else "generation"],
                unit.metered_mwh,
                unit.hours,
                unit.hours_expected,
                unit.offered_mwh,
                unit.offered_days,
                unit.forecast_mape,
                unit.forecast_bias,
            ]
            for unit in report.units
        ],
    )


def _hours(report: Report, say: dict[str, str]) -> Sheet:
    head = [
        say["day"],
        say["hour"],
        f"{say['matched']} (MWh)",
        f"{say['metered']} (MWh)",
        f"{say['instructed']} (MWh)",
        f"{say['imbalance']} (MWh)",
        "PTF (TRY/MWh)",
        "SMF (TRY/MWh)",
        f"{say['price']} (TRY/MWh)",
        f"{say['amount']} (TRY)",
        f"{say['cost']} (TRY)",
        say["note"],
    ]
    rows: list[list[Cell]] = []
    for hour in report.hours:
        local = hour.hour.astimezone(MARKET_TZ)
        rows.append(
            [
                market_day_period(hour.hour)[0].isoformat(),
                f"{local:%H:%M}",
                hour.matched_mwh,
                hour.metered_mwh,
                hour.instructed_mwh,
                hour.imbalance_mwh,
                hour.ptf,
                hour.smf,
                hour.price,
                hour.amount,
                hour.cost,
                say["provisional"] if hour.provisional else None,
            ]
        )
    return Sheet(say["hours"], head, rows)


def excel(report: Report, party: str, period: date, locale: Locale) -> tuple[str, bytes]:
    """Name and content."""
    say = _WORDS[locale]
    content = sheets(_summary(report, party, period, say), _units(report, say), _hours(report, say))
    return f"{say['file']}_{period:%Y-%m}_{plain_name(party)}.xlsx", content
