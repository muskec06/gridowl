# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Client of the EPİAŞ day-ahead market, GÖP (docs/integrations/epias-gop.md)."""

import time
from collections.abc import Sequence
from datetime import date, datetime
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

import httpx2

from gridowl.connectors import base
from gridowl.connectors.base import (
    ConnectorError,
    MarketOffer,
    MatchedHour,
    OfferPeriod,
    OfferPoint,
    PriceLimits,
    TradingLimit,
    WriteMode,
)
from gridowl.connectors.cas import CasClient
from gridowl.connectors.http import Sleep, send, send_once
from gridowl.core.time import MARKET_TZ, day_start, market_day_period, to_utc

REGION, CURRENCY, HOURLY = "TR1", "TRY", "HOURLY"


def day_text(day: date) -> str:
    """Local midnight as the service writes it: 2018-10-29T00:00:00.000+0300."""
    return day_start(day).astimezone(MARKET_TZ).strftime("%Y-%m-%dT%H:%M:%S.000%z")


def _day(text: str) -> date:
    return market_day_period(to_utc(datetime.fromisoformat(text)))[0]


def _lots(amount: float) -> int:
    if amount != int(amount):
        raise ValueError("not a whole lot")
    return int(amount)


def _offer(row: dict[str, Any]) -> MarketOffer:
    details: list[dict[str, Any]] = row["offerDetails"]
    periods: list[OfferPeriod] = []
    for detail in sorted(details, key=lambda d: int(d["startPeriod"])):
        if detail["duration"] != 1:
            raise ValueError("an hourly offer has periods of one hour")
        prices: list[dict[str, Any]] = sorted(
            detail["offerPrices"], key=lambda p: float(p["price"])
        )
        points = tuple(OfferPoint(float(p["price"]), _lots(p["amount"])) for p in prices)
        periods.append(OfferPeriod(int(detail["startPeriod"]), points))
    changed = row.get("lastModifyDate")
    return MarketOffer(
        day=_day(row["deliveryDay"]),
        version=int(row["offerVersion"]),
        changed_at=to_utc(datetime.fromisoformat(changed)) if changed else None,
        periods=tuple(periods),
    )


class GopClient:
    """`OfferGateway`. Each request needs a service ticket of its own."""

    def __init__(
        self,
        url: str,
        cas: CasClient,
        http: httpx2.Client,
        mode: WriteMode = WriteMode.PREPARE,
        sleep: Sleep = time.sleep,
    ) -> None:
        self._url = url.rstrip("/")
        parts = urlsplit(self._url)
        self._service = f"{parts.scheme}://{parts.netloc}"
        self._cas = cas
        self._http = http
        self._mode = mode
        self._sleep = sleep

    def _call(self, path: str, body: dict[str, Any], transaction: str | None = None) -> Any:
        """The `body` of the answer. With a transaction the request changes something."""
        header = {
            "transactionId": transaction or str(uuid4()),
            "application": "gridowl",
            "language": "tr",
        }
        options: dict[str, Any] = {
            "json": {"header": [{"key": k, "value": v} for k, v in header.items()], "body": body},
            "headers": {
                "gop-service-ticket": self._cas.service_ticket(self._service),
                "Accept": "application/json",
            },
        }
        url = f"{self._url}/{path}"
        if transaction is None:
            response = send(self._http, "POST", url, self._sleep, **options)
        else:
            response = send_once(self._http, "POST", url, **options)
        if response.status_code in (401, 403):
            raise ConnectorError(base.LOGIN_REFUSED, f"{path}: the ticket was refused")
        if response.status_code >= 300:
            raise ConnectorError(base.REFUSED, f"{path}: status {response.status_code}")
        unclear = base.BAD_ANSWER if transaction is None else base.UNKNOWN_OUTCOME
        try:
            answer: dict[str, Any] = response.json()
            kind, code = answer["resultType"], str(answer["resultCode"])
        except (ValueError, KeyError, TypeError):
            raise ConnectorError(unclear, f"{path}: unexpected answer") from None
        if kind == "SUCCESS" and code == "0":
            return answer.get("body")
        said = f"{answer.get('resultDescription') or ''} ({code})".strip()
        if kind == "BUSINESSERROR":
            raise ConnectorError(base.REFUSED, said)
        if kind == "SECURITYERROR":
            raise ConnectorError(base.LOGIN_REFUSED, said)
        raise ConnectorError(unclear, said)

    def is_open(self, day: date) -> bool:
        path = "offer/validatedeliveryday"
        answer = self._call(path, {"deliveryDay": day_text(day)})
        if not isinstance(answer, bool):
            raise ConnectorError(base.BAD_ANSWER, f"{path}: unexpected answer")
        return answer

    def price_limits(self, day: date) -> PriceLimits:
        path = "minmaxprice/list/effective"
        answer = self._call(path, {"effectiveDate": day_text(day)})
        try:
            return PriceLimits(float(answer["minimumPrice"]), float(answer["maximumPrice"]))
        except (ValueError, KeyError, TypeError):
            raise ConnectorError(base.BAD_ANSWER, f"{path}: unexpected answer") from None

    def trading_limit(self, day: date) -> TradingLimit | None:
        path = "tradinglimits/list"
        answer = self._call(path, {"deliveryDay": day_text(day), "regionCode": REGION})
        try:
            limits: list[dict[str, Any]] = answer["tradingLimits"] or []
            for row in limits:
                if _day(row["deliveryDay"]) == day:
                    buy, sell = row["validTotalBuyAmount"], row["validTotalSellAmount"]
                    return TradingLimit(_lots(buy), _lots(sell))
        except (ValueError, KeyError, TypeError):
            raise ConnectorError(base.BAD_ANSWER, f"{path}: unexpected answer") from None
        return None

    def _offers(self, path: str, body: dict[str, Any], day: date) -> list[MarketOffer]:
        answer = self._call(path, {**body, "offerType": HOURLY, "regionCode": REGION})
        try:
            offers: list[dict[str, Any]] = answer["offers"] or []
            rows = [_offer(row) for row in offers if row["offerType"] == HOURLY]
            if any(row.day != day for row in rows):
                raise ValueError("another day")
        except (ValueError, KeyError, TypeError):
            raise ConnectorError(base.BAD_ANSWER, f"{path}: unexpected answer") from None
        return sorted(rows, key=lambda row: row.version, reverse=True)

    def offer(self, day: date) -> MarketOffer | None:
        path = "offer/list/hourly"
        body = {"start": day_text(day), "end": day_text(day), "version": None}
        rows = self._offers(path, body, day)
        if len(rows) > 1:
            raise ConnectorError(base.BAD_ANSWER, f"{path}: more than one active offer")
        return rows[0] if rows else None

    def history(self, day: date) -> list[MarketOffer]:
        return self._offers("offer/list/history/hourly", {"deliveryDay": day_text(day)}, day)

    def results(self, day: date) -> list[MatchedHour]:
        path = "offer/offerresult"
        answer = self._call(path, {"deliveryDay": day_text(day), "region": REGION})
        try:
            rows: list[dict[str, Any]] = answer["optimizationSummaryByOrganizations"] or []
            found = [
                MatchedHour(
                    int(row["period"]), _lots(row["volume"]), float(row["marketTradePrice"])
                )
                for row in rows
                if row["offerType"] == HOURLY
            ]
            periods = {row.period for row in found}
            if len(periods) != len(found) or not periods <= set(range(1, 25)):
                raise ValueError("periods")
        except (ValueError, KeyError, TypeError):
            raise ConnectorError(base.BAD_ANSWER, f"{path}: unexpected answer") from None
        return sorted(found, key=lambda row: row.period)

    def send_offer(
        self, day: date, periods: Sequence[OfferPeriod], transaction: str
    ) -> MarketOffer:
        if self._mode is WriteMode.PREPARE:
            raise ConnectorError(base.PREPARE_ONLY, "this connection does not send")
        if not transaction:
            raise ValueError("a transaction id is needed")
        path = "offer/create/hourly"
        body = {
            "deliveryDay": day_text(day),
            "regionCode": REGION,
            "currencyCode": CURRENCY,
            "offerType": HOURLY,
            "offerDetails": [
                {
                    "startPeriod": row.period,
                    "duration": 1,
                    "endPeriod": row.period,
                    "offerPrices": [
                        {"index": index, "price": point.price, "amount": point.lots}
                        for index, point in enumerate(row.points, start=1)
                    ],
                }
                for row in periods
            ],
        }
        answer = self._call(path, body, transaction)
        try:
            offers: list[dict[str, Any]] = answer["offers"]
            [row] = offers
            return _offer(row)
        except (ValueError, KeyError, TypeError):
            raise ConnectorError(base.UNKNOWN_OUTCOME, f"{path}: unexpected answer") from None
