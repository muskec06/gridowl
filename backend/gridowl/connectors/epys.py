# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Client of the EPİAŞ settlement system (docs/integrations/epys.md). It only reads.

The service's documentation is not public any more: every path and field name here is ASSUMED.
"""

import math
from datetime import date, datetime, timedelta
from typing import Any

from gridowl.connectors import base
from gridowl.connectors.base import (
    ApprovedHour,
    ApprovedMeter,
    Collateral,
    ConnectorError,
    Invoice,
    InvoiceItem,
    SettledHour,
    SettlementVersion,
)
from gridowl.connectors.cas import CasClient
from gridowl.core.time import MARKET_TZ, day_start, next_month, to_utc

PAGE = 5000  # rows
HOUR = timedelta(hours=1)
VERSIONS, METERS, READINGS, DETAILS, INVOICES, COLLATERAL = (
    "v1/settlement/versions",
    "v1/metering/meters",
    "v1/metering/approved-readings",
    "v1/settlement/imbalance-details",
    "v1/invoice/invoices",
    "v1/collateral/status",
)


def month_text(month: date) -> str:
    return day_start(month).astimezone(MARKET_TZ).isoformat()


def _month(text: str) -> date:
    local = to_utc(datetime.fromisoformat(text)).astimezone(MARKET_TZ)
    if day_start(local.date()) != local or local.day != 1:
        raise ValueError("not the start of a month")
    return local.date()


def _number(row: dict[str, Any], name: str) -> float:
    value = row[name]
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise TypeError(name)
    if not math.isfinite(value):
        raise ValueError(name)
    return float(value)


def _text(row: dict[str, Any], name: str) -> str:
    value = row[name]
    if not isinstance(value, str) or not value.strip():
        raise TypeError(name)
    return value


def _invoice(row: dict[str, Any]) -> Invoice:
    if not isinstance(row["paid"], bool) or not row["items"]:
        raise TypeError("invoice")
    found = Invoice(
        number=_text(row, "invoiceNumber"),
        period=_month(row["period"]),
        version=_month(row["version"]),
        issued_on=date.fromisoformat(row["issueDate"]),
        due_on=date.fromisoformat(row["dueDate"]),
        paid=row["paid"],
        items=[
            InvoiceItem(
                _text(item, "code"),
                _text(item, "name"),
                _number(item, "amount"),
                _number(item, "vat"),
            )
            for item in row["items"]
        ],
    )
    if found.due_on < found.issued_on or found.version < found.period:
        raise ValueError("dates")
    return found


def _positive(row: dict[str, Any], name: str) -> float:
    value = _number(row, name)
    if value < 0:
        raise ValueError(name)
    return value


def _hour(row: dict[str, Any], period: date) -> datetime:
    hour = to_utc(datetime.fromisoformat(row["date"]))
    start, end = day_start(period), day_start(next_month(period))
    if not start <= hour < end or (hour - start) % HOUR != timedelta(0):
        raise ValueError("unexpected hour")
    return hour


class EpysClient:
    """`SettlementSource` for one participant."""

    def __init__(self, url: str, cas: CasClient) -> None:
        self._url = url.rstrip("/")
        self._cas = cas

    def _rows(self, path: str, **body: str) -> list[dict[str, Any]]:
        """All pages."""
        rows: list[dict[str, Any]] = []
        number = 1
        while True:
            page = {"number": number, "size": PAGE}
            response = self._cas.post_json(f"{self._url}/{path}", {**body, "page": page})
            if response.status_code != 200:
                raise ConnectorError(base.REFUSED, f"{path}: status {response.status_code}")
            try:
                answer: dict[str, Any] = response.json()
                items: list[dict[str, Any]] = answer["items"]
                total = int(answer["page"]["total"])
                rows += items
            except (ValueError, KeyError, TypeError):
                raise self._bad(path) from None
            if len(rows) == total:
                return rows
            if not items or len(rows) > total:
                raise self._bad(path)
            number += 1

    @staticmethod
    def _bad(path: str) -> ConnectorError:
        return ConnectorError(base.BAD_ANSWER, f"{path}: unexpected answer")

    def versions(self, period: date) -> list[SettlementVersion]:
        found: list[SettlementVersion] = []
        rows = self._rows(VERSIONS, period=month_text(period))
        try:
            for row in rows:
                published = to_utc(datetime.fromisoformat(row["publishedAt"]))
                one = SettlementVersion(_month(row["period"]), _month(row["version"]), published)
                if one.period != period or one.version < period:
                    raise ValueError("another period")
                found.append(one)
            if len({one.version for one in found}) != len(found):
                raise ValueError("a version twice")
        except (ValueError, KeyError, TypeError):
            raise self._bad(VERSIONS) from None
        return sorted(found, key=lambda one: one.version)

    def approved_meters(self, version: SettlementVersion) -> list[ApprovedMeter]:
        month = {"period": month_text(version.period), "version": month_text(version.version)}
        meters: dict[str, ApprovedMeter] = {}
        try:
            for row in self._rows(METERS, **month):
                code, read = row["meterEic"], row["read"]
                if not isinstance(code, str) or not code or not isinstance(read, bool):
                    raise TypeError("meter")
                if code in meters:
                    raise ValueError("a meter twice")
                meters[code] = ApprovedMeter(code, read, [])
            seen: set[tuple[str, datetime]] = set()
            for row in self._rows(READINGS, **month):
                hour = _hour(row, version.period)
                meter = meters[row["meterEic"]]
                if (meter.code, hour) in seen:
                    raise ValueError("an hour twice")
                seen.add((meter.code, hour))
                meter.hours.append(
                    ApprovedHour(
                        hour,
                        _positive(row, "withdrawal"),
                        _positive(row, "supply"),
                        _positive(row, "withdrawalWithLoss"),
                        _positive(row, "supplyWithLoss"),
                    )
                )
        except (ValueError, KeyError, TypeError):
            raise self._bad(READINGS) from None
        for meter in meters.values():
            meter.hours.sort(key=lambda hour: hour.start)
        return list(meters.values())

    def settled_hours(self, version: SettlementVersion) -> list[SettledHour]:
        month = {"period": month_text(version.period), "version": month_text(version.version)}
        found: dict[datetime, SettledHour] = {}
        try:
            for row in self._rows(DETAILS, **month):
                hour = _hour(row, version.period)
                if hour in found:
                    raise ValueError("an hour twice")
                found[hour] = SettledHour(
                    hour,
                    _number(row, "dayAheadQuantity"),
                    _number(row, "dayAheadAmount"),
                    _number(row, "meteredQuantity"),
                    _number(row, "imbalanceQuantity"),
                    _number(row, "imbalanceAmount"),
                )
        except (ValueError, KeyError, TypeError):
            raise self._bad(DETAILS) from None
        return [found[hour] for hour in sorted(found)]

    def invoices(self, first: date, last: date) -> list[Invoice]:
        span = {"startDate": first.isoformat(), "endDate": last.isoformat()}
        try:
            found = [_invoice(row) for row in self._rows(INVOICES, **span)]
            if any(not first <= one.issued_on <= last for one in found):
                raise ValueError("another day")
            if len({one.number for one in found}) != len(found):
                raise ValueError("an invoice twice")
        except (ValueError, KeyError, TypeError):
            raise self._bad(INVOICES) from None
        return sorted(found, key=lambda one: (one.issued_on, one.number))

    def collateral(self) -> Collateral:
        try:
            [row] = self._rows(COLLATERAL)
            until = row["completeBy"]
            return Collateral(
                _positive(row, "required"),
                _positive(row, "posted"),
                to_utc(datetime.fromisoformat(until)) if until is not None else None,
            )
        except (ValueError, KeyError, TypeError):
            raise self._bad(COLLATERAL) from None
