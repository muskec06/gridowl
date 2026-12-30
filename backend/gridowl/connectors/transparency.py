# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Client of the EPİAŞ Transparency platform (docs/integrations/epias-transparency.md)."""

import re
import time
from datetime import date, datetime, timedelta
from typing import Any

import httpx2

from gridowl.connectors import base
from gridowl.connectors.base import ConnectorError, DirectionHour, MarketPrice, SystemDirection
from gridowl.connectors.cas import CasClient
from gridowl.connectors.http import Sleep, send
from gridowl.core.time import MARKET_TZ, day_start, to_utc

_CHUNK = timedelta(days=31)
_DAY = timedelta(days=1)
_NEEDS_LOGIN = (301, 302, 401)  # the guide speaks of a redirect without a ticket


def _start(row: dict[str, Any]) -> datetime:
    """Start of the row's hour. The guide does not say whether `date` holds the clock time or
    only the day, so a given `hour` decides."""
    stamp = datetime.fromisoformat(row["date"])
    clock = re.fullmatch(r"(\d\d):(\d\d)", str(row.get("hour") or ""))
    if clock:
        local = to_utc(stamp).astimezone(MARKET_TZ)
        stamp = local.replace(hour=int(clock[1]), minute=int(clock[2]))
    return to_utc(stamp)


def _direction(text: str) -> SystemDirection:
    """The words are not in the guide; these are the ones of the platform's reports."""
    lower = text.replace("İ", "i").lower()
    for part, direction in (
        ("fazla", SystemDirection.SURPLUS),
        ("surplus", SystemDirection.SURPLUS),
        ("denge", SystemDirection.BALANCED),
        ("balance", SystemDirection.BALANCED),
        ("aç", SystemDirection.DEFICIT),
        ("deficit", SystemDirection.DEFICIT),
    ):
        if part in lower:
            return direction
    raise ValueError("unknown system direction")


class TransparencyClient:
    """`MarketData`. Every request carries the TGT itself, not a service ticket."""

    def __init__(
        self, url: str, cas: CasClient, http: httpx2.Client, sleep: Sleep = time.sleep
    ) -> None:
        self._url = url.rstrip("/")
        self._cas = cas
        self._http = http
        self._sleep = sleep

    def _post(self, path: str, body: dict[str, str]) -> httpx2.Response:
        for _ in range(2):
            ticket = self._cas.ticket()
            response = send(
                self._http,
                "POST",
                f"{self._url}/v1/markets/{path}",
                self._sleep,
                json=body,
                headers={"TGT": ticket, "Accept": "application/json"},
            )
            if response.status_code not in _NEEDS_LOGIN:
                return response
            self._cas.forget(ticket)
        raise ConnectorError(base.LOGIN_REFUSED, "a new ticket was refused")

    def _rows(self, path: str, **body: str) -> list[tuple[datetime, dict[str, Any]]]:
        response = self._post(path, body)
        if response.status_code != 200:
            raise ConnectorError(base.REFUSED, f"{path}: status {response.status_code}")
        try:
            answer: dict[str, Any] = response.json()
            items: list[dict[str, Any]] = answer["items"] or []
            page: dict[str, Any] = answer.get("page") or {}
            total: int | None = page.get("total")
            if total is not None and total > len(items):
                raise ValueError("only a part of the rows came")
            rows = [(_start(row), row) for row in items]
            if len({start for start, _ in rows}) != len(rows):
                raise ValueError("an hour came twice")
        except (ValueError, KeyError, TypeError, AttributeError):
            raise ConnectorError(base.BAD_ANSWER, f"{path}: unexpected answer") from None
        return sorted(rows, key=lambda row: row[0])

    def _range(self, path: str, first: date, last: date) -> list[tuple[datetime, dict[str, Any]]]:
        """In parts, because the guide does not say how long a range may be."""
        found: list[tuple[datetime, dict[str, Any]]] = []
        while first <= last:
            until = min(first + _CHUNK - _DAY, last)
            start = day_start(first).astimezone(MARKET_TZ)
            end = day_start(until + _DAY).astimezone(MARKET_TZ) - timedelta(hours=1)
            rows = self._rows(path, startDate=start.isoformat(), endDate=end.isoformat())
            found += [row for row in rows if start <= row[0] <= end]
            first = until + _DAY
        return found

    @staticmethod
    def _prices(
        path: str, rows: list[tuple[datetime, dict[str, Any]]], name: str, *, final: bool = True
    ) -> list[MarketPrice]:
        try:
            return [
                MarketPrice(start, float(row[name]), final)
                for start, row in rows
                if row[name] is not None
            ]
        except (ValueError, KeyError, TypeError):
            raise ConnectorError(base.BAD_ANSWER, f"{path}: price row") from None

    def day_ahead_prices(self, first: date, last: date) -> list[MarketPrice]:
        path = "dam/data/mcp"
        prices = self._prices(path, self._range(path, first, last), "price")
        start, end = day_start(last), day_start(last + _DAY)
        if any(price.start >= start for price in prices):
            return prices
        path = "dam/data/interim-mcp"
        rows = self._rows(path, startDate=start.astimezone(MARKET_TZ).isoformat())
        rows = [row for row in rows if start <= row[0] < end]
        return prices + self._prices(path, rows, "marketTradePrice", final=False)

    def system_marginal_prices(self, first: date, last: date) -> list[MarketPrice]:
        path = "bpm/data/system-marginal-price"
        return self._prices(path, self._range(path, first, last), "systemMarginalPrice")

    def system_directions(self, first: date, last: date) -> list[DirectionHour]:
        path = "bpm/data/system-direction"
        try:
            return [
                DirectionHour(start, _direction(row["systemDirection"]))
                for start, row in self._range(path, first, last)
                if row["systemDirection"]
            ]
        except (ValueError, KeyError, TypeError, AttributeError):
            raise ConnectorError(base.BAD_ANSWER, f"{path}: direction row") from None
