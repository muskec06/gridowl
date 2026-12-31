# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""EPİAŞ's settlement system over the demo meters. Paths and fields are assumed, as the client's.

A month is published on the 8th of the next one at noon and corrected a month later. The approved
values are those of the meters, except:
- the first version lacks the readings of one meter, the correction has them;
- one meter counts 2 % more from the 10th to the 14th of every month;
- one meter has no hours on the 20th.

The settlement's detail is that of the consumption: the plants are settled with others. On the 15th
at 18:00 half a MWh was bought intraday, of which nobody else tells.

Every version brings an invoice, a correction only of what it changed; it is due eight days later,
moved off a weekend, and paid at noon of that day. The collateral is always enough unless
`collateral` says otherwise.
"""

from collections.abc import Callable
from datetime import date, datetime, timedelta
from functools import lru_cache
from typing import Any

import numpy as np
import pandas as pd
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from gridowl.connectors.base import SystemDirection
from gridowl.connectors.epys import (
    COLLATERAL,
    DETAILS,
    INVOICES,
    METERS,
    READINGS,
    VERSIONS,
    month_text,
)
from gridowl.core.time import MARKET_TZ, day_start, next_month, utc_now
from gridowl.market.service import Rules
from gridowl.settlement.imbalance_price import price
from sim.cas.app import CasSimulator
from sim.demo import consumption, generation, market, trading

UNREAD, HIGHER, GAP = "90000005", "90000003", "90000004"
LOSS = 0.02  # share of the transmission losses


def meter_code(meter_id: str) -> str:
    return f"DEMO-METER-{meter_id}"


def publications(period: date) -> list[tuple[date, datetime]]:
    """Version month and moment of each settlement of the month."""
    found: list[tuple[date, datetime]] = []
    version = period
    for _ in range(2):
        out_at = day_start(next_month(version)) + timedelta(days=7, hours=12)
        found.append((version, out_at))
        version = next_month(version)
    return found


@lru_cache(maxsize=16)
def _readings(period: date, corrected: bool) -> list[dict[str, Any]]:
    start, end = day_start(period), day_start(next_month(period))
    rows: list[dict[str, Any]] = []

    def add(meter_id: str, frame: Any, *, supply: bool) -> None:
        for stamp, kwh in frame.items():
            local = stamp.to_pydatetime().astimezone(MARKET_TZ)
            if meter_id == GAP and local.day == 20:
                continue
            higher = meter_id == HIGHER and 10 <= local.day <= 14
            mwh = float(kwh) / 1000 * (1.02 if higher else 1)
            settled = mwh * (1 - LOSS / 2 if supply else 1 + LOSS / 2)
            rows.append(
                {
                    "meterEic": meter_code(meter_id),
                    "date": local.isoformat(),
                    "withdrawal": 0.0 if supply else round(mwh, 6),
                    "supply": round(mwh, 6) if supply else 0.0,
                    "withdrawalWithLoss": 0.0 if supply else round(settled, 6),
                    "supplyWithLoss": round(settled, 6) if supply else 0.0,
                }
            )

    for meter in consumption.METERS:
        if corrected or meter.meter_id != UNREAD:
            frame = consumption.consumption(meter.meter_id, start, end)
            add(meter.meter_id, frame["consumption_kwh"], supply=False)
    for plant in generation.PLANTS:
        frame = generation.generation(plant.plant_id, start, end)
        add(plant.plant_id, frame["generation_kwh"], supply=True)
    return rows


DIRECTIONS = {-1: SystemDirection.DEFICIT, 0: SystemDirection.BALANCED, 1: SystemDirection.SURPLUS}


@lru_cache(maxsize=16)
def _details(period: date, corrected: bool) -> list[dict[str, Any]]:
    start, end = day_start(period), day_start(next_month(period))
    used: dict[str, float] = {}
    for row in _readings(period, corrected):
        used[row["date"]] = used.get(row["date"], 0.0) + row["withdrawalWithLoss"]
    rows: list[dict[str, Any]] = []
    lots = trading.purchases(start, end)
    prices = market.market(start, end).reindex(lots.index)
    columns = [prices[name].to_numpy(dtype=np.float64).tolist() for name in ("ptf", "smf")]
    ways = prices["direction"].to_numpy(dtype=np.int64).tolist()
    stamps = pd.DatetimeIndex(lots.index)
    for stamp, bought, ptf, smf, way in zip(stamps, lots.tolist(), *columns, ways, strict=True):
        local = stamp.to_pydatetime().astimezone(MARKET_TZ)
        intraday = 0.5 if (local.day, local.hour) == (15, 18) else 0.0
        matched, metered = bought / 10, -used[local.isoformat()]
        imbalance = matched + metered + intraday
        worth = price(
            local.date(),
            Rules(),
            surplus=imbalance > 0,
            ptf=ptf,
            smf=smf,
            direction=DIRECTIONS[way],
        )
        rows.append(
            {
                "date": local.isoformat(),
                "dayAheadQuantity": matched,
                "dayAheadAmount": round(-matched * ptf, 2),
                "meteredQuantity": round(metered, 6),
                "imbalanceQuantity": round(imbalance, 6),
                "imbalanceAmount": round(imbalance * (worth or 0.0), 2),
            }
        )
    return rows


VAT = 0.2
FEE = 1.25  # TRY/MWh of traded energy; not the real one


def due_date(issued: date) -> date:
    due = issued + timedelta(days=8)
    return due + timedelta(days=max(0, 7 - due.weekday()) if due.weekday() > 4 else 0)


@lru_cache(maxsize=32)
def _items(period: date, corrected: bool) -> list[dict[str, Any]]:
    rows = _details(period, corrected)
    earlier = _details(period, False) if corrected else []

    def change(name: str) -> float:
        return sum(row[name] for row in rows) - sum(row[name] for row in earlier)

    traded = 0.0 if corrected else sum(row["dayAheadQuantity"] for row in rows)
    found = [
        ("GOP", "Gün Öncesi Piyasası Tutarı", change("dayAheadAmount")),
        ("EDT", "Enerji Dengesizlik Tutarı", change("imbalanceAmount")),
        ("PIU", "Piyasa İşletim Ücreti", -FEE * traded),
    ]
    return [
        {"code": code, "name": name, "amount": round(amount, 2), "vat": round(VAT * amount, 2)}
        for code, name, amount in found
        if round(amount, 2)
    ]


class EpysSimulator:
    def __init__(self, cas: CasSimulator, clock: Callable[[], datetime] = utc_now) -> None:
        self._cas = cas
        self._clock = clock
        self.republished: dict[date, datetime] = {}  # a month's first version came out again
        self.requests: list[str] = []
        self.collateral: dict[str, Any] = {
            "required": 9_000_000.0,
            "posted": 10_000_000.0,
            "completeBy": None,
        }
        self.app = self._make_app()

    def _versions(self, period: date) -> dict[date, datetime]:
        out = dict(publications(period))
        if period in self.republished:
            out[period] = self.republished[period]
        return {version: at for version, at in out.items() if at <= self._clock()}

    def _invoices(self, first: date, last: date) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        period = first.replace(day=1)
        for _ in range(2):
            period = (period - timedelta(days=1)).replace(day=1)
        while period <= last:
            for version, at in publications(period):
                issued = at.astimezone(MARKET_TZ).date()
                items = _items(period, version > period)
                if not first <= issued <= last or at > self._clock() or not items:
                    continue
                due = due_date(issued)
                rows.append(
                    {
                        "invoiceNumber": f"DEMO{period:%Y%m}{version:%m}",
                        "period": month_text(period),
                        "version": month_text(version),
                        "issueDate": issued.isoformat(),
                        "dueDate": due.isoformat(),
                        "paid": self._clock() >= day_start(due) + timedelta(hours=12),
                        "items": items,
                    }
                )
            period = next_month(period)
        return rows

    def _answer(self, path: str, body: dict[str, Any]) -> list[dict[str, Any]]:
        if path == COLLATERAL:
            return [self.collateral]
        if path == INVOICES:
            span = (date.fromisoformat(body[name]) for name in ("startDate", "endDate"))
            return self._invoices(*span)
        period = datetime.fromisoformat(body["period"]).date()
        versions = self._versions(period)
        if path == VERSIONS:
            return [
                {
                    "period": month_text(period),
                    "version": month_text(version),
                    "publishedAt": at.astimezone(MARKET_TZ).isoformat(),
                }
                for version, at in versions.items()
            ]
        version = datetime.fromisoformat(body["version"]).date()
        if version not in versions:
            raise ValueError("no such version")
        corrected = version > period
        if path == READINGS:
            return _readings(period, corrected)
        if path == DETAILS:
            return _details(period, corrected)
        ids = [meter.meter_id for meter in consumption.METERS]
        ids += [plant.plant_id for plant in generation.PLANTS]
        return [{"meterEic": meter_code(one), "read": corrected or one != UNREAD} for one in ids]

    def _make_app(self) -> FastAPI:
        app = FastAPI()

        @app.post("/{path:path}")
        async def ask(path: str, request: Request) -> JSONResponse:  # pyright: ignore[reportUnusedFunction]
            if not self._cas.knows(request.headers.get("TGT")):
                return JSONResponse({"message": "TGT"}, status_code=401)
            if path not in (VERSIONS, METERS, READINGS, DETAILS, INVOICES, COLLATERAL):
                return JSONResponse({"message": "path"}, status_code=404)
            self.requests.append(path)
            body: dict[str, Any] = await request.json()
            try:
                rows = self._answer(path, body)
                number, size = int(body["page"]["number"]), int(body["page"]["size"])
            except (ValueError, KeyError, TypeError) as error:
                return JSONResponse({"message": str(error)}, status_code=400)
            page = {"number": number, "size": size, "total": len(rows)}
            return JSONResponse({"items": rows[(number - 1) * size : number * size], "page": page})

        return app
