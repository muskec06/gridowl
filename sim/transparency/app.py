# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The Transparency platform's ticket and market services over the demo prices.

Fields and paths follow the public guide. What the guide leaves open and this simulator assumes
is listed in docs/integrations/epias-transparency.md: when values come out, that unpublished
hours are left out, and the words for the direction of the system.
"""

import secrets
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Annotated, Any

import pandas as pd
from fastapi import FastAPI, Form, Header, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import AwareDatetime, BaseModel

from gridowl.core.time import MARKET_TZ, day_start, market_day_period, utc_now
from sim.demo.market import DIRECTIONS, market

Clock = Callable[[], datetime]
Ticket = Annotated[str | None, Header(alias="TGT")]
USER, PASSWORD = "demo", "demo"  # simulator only
TICKET_LIFETIME = timedelta(hours=2)
INTERIM_AT, FINAL_AT = timedelta(hours=13, minutes=30), timedelta(hours=14)  # the day before
BALANCING_DELAY = timedelta(hours=4)  # after the end of the hour
CORRECTED_AFTER = timedelta(days=1)
HOUR, DAY = timedelta(hours=1), timedelta(days=1)


class Range(BaseModel):
    startDate: AwareDatetime
    endDate: AwareDatetime


class Start(BaseModel):
    startDate: AwareDatetime


def _published(hour: datetime, at: timedelta) -> datetime:
    """When the day-ahead price of an hour comes out."""
    return day_start(market_day_period(hour)[0] - DAY) + at


def create_transparency(clock: Clock = utc_now) -> FastAPI:
    app = FastAPI()
    tickets: dict[str, datetime] = {}

    def check(ticket: str | None) -> None:
        if ticket is None or tickets.get(ticket, clock()) <= clock():
            raise HTTPException(401)

    def answer(
        start: datetime, end: datetime, row: Callable[[datetime, Any], dict[str, Any] | None]
    ) -> dict[str, Any]:
        if end < start:
            raise HTTPException(400)
        items: list[dict[str, Any]] = []
        frame = market(start, end + HOUR)
        for stamp, values in zip(
            pd.DatetimeIndex(frame.index), frame.itertuples(index=False), strict=True
        ):
            fields = row(stamp.to_pydatetime(), values)
            if fields is not None:
                local = stamp.tz_convert(str(MARKET_TZ))
                items.append({"date": local.isoformat(), "hour": local.strftime("%H:%M"), **fields})
        return {"items": items, "page": None}

    @app.post("/cas/v1/tickets", status_code=201)
    def ticket(  # pyright: ignore[reportUnusedFunction]
        username: Annotated[str, Form()], password: Annotated[str, Form()]
    ) -> PlainTextResponse:
        if (username, password) != (USER, PASSWORD):
            raise HTTPException(401)
        value = f"TGT-{secrets.token_hex(16)}"
        tickets[value] = clock() + TICKET_LIFETIME
        return PlainTextResponse(value, status_code=201)

    markets = "/electricity-service/v1/markets"

    @app.post(f"{markets}/dam/data/mcp")
    def mcp(body: Range, tgt: Ticket = None) -> dict[str, Any]:  # pyright: ignore[reportUnusedFunction]
        check(tgt)

        def row(hour: datetime, values: Any) -> dict[str, Any] | None:
            return {"price": values.ptf} if _published(hour, FINAL_AT) <= clock() else None

        return answer(body.startDate, body.endDate, row)

    @app.post(f"{markets}/dam/data/interim-mcp")
    def interim(body: Start, tgt: Ticket = None) -> dict[str, Any]:  # pyright: ignore[reportUnusedFunction]
        check(tgt)

        def row(hour: datetime, values: Any) -> dict[str, Any] | None:
            out = _published(hour, INTERIM_AT) <= clock()
            return {"marketTradePrice": values.first_ptf} if out else None

        return answer(body.startDate, body.startDate + 23 * HOUR, row)

    @app.post(f"{markets}/bpm/data/system-marginal-price")
    def smp(body: Range, tgt: Ticket = None) -> dict[str, Any]:  # pyright: ignore[reportUnusedFunction]
        check(tgt)

        def row(hour: datetime, values: Any) -> dict[str, Any] | None:
            out_at = hour + HOUR + BALANCING_DELAY
            if out_at > clock():
                return None
            corrected = out_at + CORRECTED_AFTER <= clock()
            return {"systemMarginalPrice": values.smf if corrected else values.first_smf}

        return answer(body.startDate, body.endDate, row)

    @app.post(f"{markets}/bpm/data/system-direction")
    def direction(body: Range, tgt: Ticket = None) -> dict[str, Any]:  # pyright: ignore[reportUnusedFunction]
        check(tgt)

        def row(hour: datetime, values: Any) -> dict[str, Any] | None:
            if hour + HOUR + BALANCING_DELAY > clock():
                return None
            return {"systemDirection": DIRECTIONS[int(values.direction)]}

        return answer(body.startDate, body.endDate, row)

    return app
