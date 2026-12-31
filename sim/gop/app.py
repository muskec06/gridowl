# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The day-ahead market's offer services for one participant.

Paths, message frame and fields follow the public guide. What it leaves open and this simulator
assumes is listed in docs/integrations/epias-gop.md: when a day opens and closes, the result codes,
the status for a refused ticket, when results come out and that quantities of the trading
limit are lots.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from itertools import pairwise
from typing import Annotated, Any

import numpy as np
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime, BaseModel, Field

from gridowl.connectors.gop import CURRENCY, HOURLY, REGION, day_text
from gridowl.core.time import MARKET_TZ, day_start, market_day_period, utc_now
from sim.cas.app import USER, CasSimulator
from sim.demo.market import limit, market
from sim.transparency.app import FINAL_AT, INTERIM_AT, published

Clock = Callable[[], datetime]
ServiceTicket = Annotated[str | None, Header(alias="gop-service-ticket")]
DAY = timedelta(days=1)
CLOSES_AT = timedelta(hours=12, minutes=30)  # local, the day before delivery
OPENS_DAYS_AHEAD = 14
BUY_LIMIT, SELL_LIMIT = 5000, 2000  # lots a day
REST = "/rest"


class Entry(BaseModel):
    key: str
    value: str


class Frame[Body](BaseModel):
    header: list[Entry]
    body: Body


class DeliveryDay(BaseModel):
    deliveryDay: AwareDatetime


class EffectiveDate(BaseModel):
    effectiveDate: AwareDatetime


class ResultQuery(BaseModel):
    deliveryDay: AwareDatetime
    region: str


class ListQuery(BaseModel):
    start: AwareDatetime
    end: AwareDatetime
    offerType: str
    regionCode: str
    version: int | None = None


class Price(BaseModel):
    index: int
    price: float
    amount: float


class Detail(BaseModel):
    startPeriod: int
    duration: int
    endPeriod: int
    offerPrices: list[Price] = Field(min_length=1)


class OfferBody(BaseModel):
    currencyCode: str
    deliveryDay: AwareDatetime
    offerType: str
    regionCode: str
    offerDetails: list[Detail]


class Refused(Exception):
    """A business rule says no."""

    def __init__(self, code: str, text: str) -> None:
        super().__init__(text)
        self.code = code


@dataclass
class Kept:
    version: int
    at: datetime
    details: list[Detail]


def _ok(body: Any) -> dict[str, Any]:
    return {
        "resultCode": "0",
        "resultDescription": "OK",
        "body": body,
        "resultType": "SUCCESS",
    }


def _check(body: OfferBody) -> None:
    if (body.currencyCode, body.offerType, body.regionCode) != (CURRENCY, HOURLY, REGION):
        raise Refused("SIM-1", "Para birimi, teklif tipi ya da bölge geçerli değil")
    periods = [detail.startPeriod for detail in body.offerDetails]
    if not periods or len(set(periods)) != len(periods) or not set(periods) <= set(range(1, 25)):
        raise Refused("SIM-2", "Teklif periyotları geçerli değil")
    top = limit(market_day_period(body.deliveryDay)[0])
    buys = sells = 0.0
    for detail in body.offerDetails:
        points = sorted(detail.offerPrices, key=lambda point: point.index)
        if detail.duration != 1 or detail.endPeriod != detail.startPeriod:
            raise Refused("SIM-2", "Teklif periyotları geçerli değil")
        if points[0].price != 0 or points[-1].price != top or len(points) < 2:
            raise Refused("SIM-3", "Asgari ve azami fiyat seviyeleri bulunmalıdır")
        if any(point.amount != int(point.amount) for point in points):
            raise Refused("SIM-4", "Miktar tam lot olmalıdır")
        if any(b.price <= a.price or b.amount > a.amount for a, b in pairwise(points)):
            raise Refused("SIM-5", "Fiyat artarken miktar artamaz")
        buys += max(0, *(point.amount for point in points))
        sells += max(0, *(-point.amount for point in points))
    if buys > BUY_LIMIT or sells > SELL_LIMIT:
        raise Refused("SIM-6", "Ticaret limiti aşıldı")


class GopSimulator:
    """`app` answers the clients. For the next offer a test can ask for trouble: the offer arrives
    but its answer gets lost, neither arrives, or the market refuses it."""

    def __init__(self, cas: CasSimulator, clock: Clock = utc_now) -> None:
        self._cas = cas
        self._clock = clock
        self.offers: dict[date, list[Kept]] = {}
        self.lose_next_answer = self.drop_next_offer = self.refuse_next_offer = False
        self.matched_share = 1.0  # less than all, as when supply and demand do not meet
        self.price_slip = 0.0  # TRY/MWh on top of the published price
        self.app = self._make_app()

    def _open(self, day: date) -> bool:
        today = market_day_period(self._clock())[0]
        closed = self._clock() >= day_start(day - DAY) + CLOSES_AT
        return not closed and day <= today + OPENS_DAYS_AHEAD * DAY

    def _enter(self, request: Request, ticket: str | None, header: list[Entry]) -> None:
        service = f"{request.url.scheme}://{request.url.netloc}"
        if not self._cas.use(ticket, service):
            raise HTTPException(401)
        if not {"transactionId", "application"} <= {entry.key for entry in header if entry.value}:
            raise Refused("SIM-0", "transactionId ve application zorunludur")

    def _row(self, day: date, kept: Kept) -> dict[str, Any]:
        return {
            "deliveryDay": day_text(day),
            "offerType": HOURLY,
            "regionCode": REGION,
            "currencyCode": CURRENCY,
            "user": USER,
            "state": None,
            "lastModifyDate": kept.at.astimezone(MARKET_TZ).strftime("%Y-%m-%dT%H:%M:%S.000%z"),
            "offerVersion": kept.version,
            "offerDetails": [
                {**detail.model_dump(), "offerDetailId": kept.version * 100 + detail.startPeriod}
                for detail in kept.details
            ],
        }

    def _matched(self, day: date, detail: Detail) -> dict[str, Any]:
        """The offer read at the price of the hour, between two points along a straight line."""
        hour = day_start(day) + timedelta(hours=detail.startPeriod - 1)
        final = published(hour, FINAL_AT) <= self._clock()
        known = market(hour, hour + timedelta(hours=1)).iloc[0]
        price = round(float(known["ptf"] if final else known["first_ptf"]) + self.price_slip, 2)
        points = sorted(detail.offerPrices, key=lambda point: point.price)
        amount = np.interp(price, [p.price for p in points], [p.amount for p in points])
        return {
            "period": detail.startPeriod,
            "duration": 1,
            "offerType": HOURLY,
            "volume": int(float(amount) * self.matched_share),
            "marketTradePrice": price,
            "offerDetailResponses": [
                {"price": point.price, "amount": point.amount} for point in points
            ],
        }

    def _make_app(self) -> FastAPI:
        app = FastAPI()

        @app.exception_handler(Refused)
        def refused(_: Request, error: Refused) -> JSONResponse:  # pyright: ignore[reportUnusedFunction]
            return JSONResponse(
                {
                    "resultCode": error.code,
                    "resultDescription": str(error),
                    "body": None,
                    "resultType": "BUSINESSERROR",
                }
            )

        @app.post(f"{REST}/offer/validatedeliveryday")
        def is_open(  # pyright: ignore[reportUnusedFunction]
            request: Request, frame: Frame[DeliveryDay], ticket: ServiceTicket = None
        ) -> dict[str, Any]:
            self._enter(request, ticket, frame.header)
            return _ok(self._open(market_day_period(frame.body.deliveryDay)[0]))

        @app.post(f"{REST}/minmaxprice/list/effective")
        def price_limits(  # pyright: ignore[reportUnusedFunction]
            request: Request, frame: Frame[EffectiveDate], ticket: ServiceTicket = None
        ) -> dict[str, Any]:
            self._enter(request, ticket, frame.header)
            top = limit(market_day_period(frame.body.effectiveDate)[0])
            return _ok({"minimumPrice": 0.0, "maximumPrice": top, "active": True})

        @app.post(f"{REST}/tradinglimits/list")
        def trading_limits(  # pyright: ignore[reportUnusedFunction]
            request: Request, frame: Frame[DeliveryDay], ticket: ServiceTicket = None
        ) -> dict[str, Any]:
            self._enter(request, ticket, frame.header)
            day = market_day_period(frame.body.deliveryDay)[0]
            rows = [
                {
                    "deliveryDay": day_text(day - n * DAY),
                    "regionCode": REGION,
                    "totalBuyAmount": BUY_LIMIT,
                    "totalSellAmount": SELL_LIMIT,
                    "validTotalBuyAmount": BUY_LIMIT,
                    "validTotalSellAmount": SELL_LIMIT,
                }
                for n in range(3)
            ]
            return _ok({"tradingLimits": rows})

        @app.post(f"{REST}/offer/list/hourly")
        def offers(  # pyright: ignore[reportUnusedFunction]
            request: Request, frame: Frame[ListQuery], ticket: ServiceTicket = None
        ) -> dict[str, Any]:
            self._enter(request, ticket, frame.header)
            first = market_day_period(frame.body.start)[0]
            last = market_day_period(frame.body.end)[0]
            rows = [
                self._row(day, kept)
                for day, versions in sorted(self.offers.items())
                if first <= day <= last
                for kept in versions
                if kept.version == (frame.body.version or versions[-1].version)
            ]
            return _ok({"offers": rows})

        @app.post(f"{REST}/offer/list/history/hourly")
        def history(  # pyright: ignore[reportUnusedFunction]
            request: Request, frame: Frame[DeliveryDay], ticket: ServiceTicket = None
        ) -> dict[str, Any]:
            self._enter(request, ticket, frame.header)
            day = market_day_period(frame.body.deliveryDay)[0]
            return _ok({"offers": [self._row(day, k) for k in self.offers.get(day, [])]})

        @app.post(f"{REST}/offer/offerresult")
        def results(  # pyright: ignore[reportUnusedFunction]
            request: Request, frame: Frame[ResultQuery], ticket: ServiceTicket = None
        ) -> dict[str, Any]:
            self._enter(request, ticket, frame.header)
            day = market_day_period(frame.body.deliveryDay)[0]
            out = published(day_start(day), INTERIM_AT) <= self._clock()
            kept = self.offers.get(day) if out else None
            rows = [self._matched(day, detail) for detail in kept[-1].details] if kept else []
            return _ok({"optimizationSummaryByOrganizations": rows})

        @app.post(f"{REST}/offer/create/hourly")
        def create(  # pyright: ignore[reportUnusedFunction]
            request: Request, frame: Frame[OfferBody], ticket: ServiceTicket = None
        ) -> dict[str, Any]:
            self._enter(request, ticket, frame.header)
            day = market_day_period(frame.body.deliveryDay)[0]
            if not self._open(day):
                raise Refused("SIM-7", "Teslim günü teklife kapalı")
            _check(frame.body)
            if self.drop_next_offer:
                self.drop_next_offer = False
                raise HTTPException(504)
            if self.refuse_next_offer:
                self.refuse_next_offer = False
                raise Refused("SIM-8", "Teklif kabul edilmedi")
            versions = self.offers.setdefault(day, [])
            kept = Kept(len(versions) + 1, self._clock(), frame.body.offerDetails)
            versions.append(kept)
            if self.lose_next_answer:
                self.lose_next_answer = False
                raise HTTPException(502)
            return _ok({"offers": [self._row(day, kept)]})

        return app
