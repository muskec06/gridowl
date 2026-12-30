# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The portal's token and data services over the demo series.

Answers follow the vendor guide. Points the guide leaves open and this simulator assumes:
times are local (yyyyMMddHHmmss), energies are kWh after the multiplier, hourly rows are in
`ResultList`, `St` 0 is a normal reading and 1 an estimated one.
"""

import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import pandas as pd
from fastapi import APIRouter, FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, Field

from gridowl.core.time import MARKET_TZ, market_day_period, utc_now
from sim.demo import consumption, generation
from sim.demo.clock import rng

Clock = Callable[[], datetime]
PREFIX = "/aril-portalserver/customer-rest-api"
TOKEN_LIFETIME = timedelta(minutes=20)
TIME_FORMAT = "%Y%m%d%H%M%S"
PLANT, SUBSCRIBER = 15, 2
USER, PASSWORD = "demo", "demo"  # simulator only


@dataclass(frozen=True)
class Owner:
    """One subscription that the portal user may see."""

    serno: int
    definition_type: int
    title: str
    meter_serial: str
    installed_power: float

    @property
    def is_plant(self) -> bool:
        return self.definition_type == PLANT


def plant_owner(plant: generation.DemoPlant) -> Owner:
    return Owner(int(plant.plant_id), PLANT, plant.name, f"S{plant.plant_id}", plant.capacity_kw)


def meter_owner(meter: consumption.DemoMeter) -> Owner:
    power = meter.night_kwh + meter.open_kwh
    return Owner(int(meter.meter_id), SUBSCRIBER, meter.name, f"S{meter.meter_id}", power)


class Credentials(BaseModel):
    UserCode: str
    Password: str


class Paging(BaseModel):
    PageNumber: int = Field(ge=1)
    PageSize: int = Field(ge=1, le=1000)


class ConsumptionQuery(BaseModel):
    OwnerSerno: int
    StartDate: str
    EndDate: str
    OwnerType: int
    IncludeLoadProfiles: bool = False
    WithoutMultiplier: bool = False
    MergeResult: bool = True


def _format(moment: datetime) -> str:
    return moment.astimezone(MARKET_TZ).strftime(TIME_FORMAT)


def _parse(text: str) -> datetime:
    try:
        return datetime.strptime(text, TIME_FORMAT).replace(tzinfo=MARKET_TZ)
    except ValueError:
        raise HTTPException(409, "invalid date") from None


def _readings(owner: Owner, start: datetime, end: datetime, now: datetime) -> pd.DataFrame:
    """Supply and withdrawal that have reached the portal at `now`."""
    if owner.is_plant:
        until = min(end, now - consumption.USUAL_DELAY - timedelta(minutes=59))
        return generation.generation(str(owner.serno), start, max(until, start))
    frame = consumption.arrived(str(owner.serno), start, end, now)
    return frame.assign(generation_kwh=0.0)


def _row(owner: Owner, stamp: datetime, withdrawal: float, supply: float) -> dict[str, Any]:
    day, period = market_day_period(stamp)
    draw = rng(f"estimated-{owner.serno}", day)
    estimated = draw.random() < 0.02 and period in {int(p) for p in draw.integers(1, 25, 3)}
    return {
        "Pd": int(_format(stamp)),
        "Cn": withdrawal,
        "Gn": supply,
        "Ri": round(withdrawal * 0.12, 3),
        "Rc": round(withdrawal * 0.03, 3),
        "Rio": 0.0,
        "Rco": 0.0,
        "Addcn": withdrawal if estimated and not owner.is_plant else 0.0,
        "Addgn": supply if estimated and owner.is_plant else 0.0,
        "Rir": 12.0 if withdrawal else 0.0,
        "Rcr": 3.0 if withdrawal else 0.0,
        "Riro": 0.0,
        "Rcor": 0.0,
        "Ml": 1.0,
        "St": 1 if estimated else 0,
    }


def create_portal(
    owners: list[Owner], clock: Clock = utc_now, user: str = USER, password: str = PASSWORD
) -> FastAPI:
    """One distribution company's portal with its own user and subscriptions."""
    app = FastAPI(title="Aril OSOS simulator")
    tokens: dict[str, datetime] = {}
    by_serno = {owner.serno: owner for owner in owners}
    router = APIRouter(prefix=PREFIX)

    def subscriptions(body: Paging) -> dict[str, Any]:
        first = (body.PageNumber - 1) * body.PageSize
        rows: list[dict[str, Any]] = []
        for owner in owners[first : first + body.PageSize]:
            now = clock()
            recent = _readings(owner, now - timedelta(days=5), now, now)
            last = recent.index[-1].to_pydatetime() + timedelta(hours=1) if len(recent) else None
            rows.append(
                {
                    "SubscriptionSerno": owner.serno,
                    "DefinitionType": owner.definition_type,
                    "IdentifierValue": str(owner.serno),
                    "Title": owner.title,
                    "MeterSerial": owner.meter_serial,
                    "Multiplier": 1.0,
                    "LastEndexDate": int(_format(last)) if last else None,
                    "LastProfileDate": int(_format(last)) if last else None,
                    "InstalledPower": owner.installed_power,
                }
            )
        return {"ResultList": rows}

    def consumptions(body: ConsumptionQuery) -> dict[str, Any]:
        owner = by_serno.get(body.OwnerSerno)
        if owner is None:
            raise HTTPException(403, "no permission for this subscription")
        if owner.definition_type != body.OwnerType:
            raise HTTPException(409, "owner type does not match")
        start, end = _parse(body.StartDate), _parse(body.EndDate)
        if end <= start:
            raise HTTPException(409, "end date is not after start date")
        frame = _readings(owner, start, end, clock())
        rows = [
            _row(owner, pd.Timestamp(stamp).to_pydatetime(), float(withdrawal), float(supply))
            for stamp, withdrawal, supply in zip(
                frame.index, frame["consumption_kwh"], frame["generation_kwh"], strict=True
            )
        ]
        return {"ResultList": rows}

    services: dict[str, tuple[type[BaseModel], Callable[[Any], dict[str, Any]]]] = {
        "GetCustomerPortalSubscriptions": (Paging, subscriptions),
        "GetOwnerConsumptions": (ConsumptionQuery, consumptions),
    }

    @router.put("/generate-token", status_code=201)
    def generate_token(body: Credentials) -> str:
        if body.UserCode != user or not secrets.compare_digest(
            body.Password.encode(), password.encode()
        ):
            raise HTTPException(400, "login failed")
        token = secrets.token_urlsafe(24)
        tokens[token] = clock()
        return token

    @router.post("/proxy-aril/{service}")
    async def call(
        service: str, request: Request, aril_service_token: str = Header(default="")
    ) -> dict[str, Any]:
        last_used = tokens.get(aril_service_token)
        if last_used is None or clock() - last_used > TOKEN_LIFETIME:
            tokens.pop(aril_service_token, None)
            raise HTTPException(401, "token is not valid")
        if service not in services:
            raise HTTPException(400, "unknown service")
        model, handler = services[service]
        try:
            body = model.model_validate(await request.json())
        except ValueError:
            raise HTTPException(409, "invalid request") from None
        result = handler(body)
        tokens[aril_service_token] = clock()  # a successful call extends the token
        return result

    app.include_router(router)
    return app


def create_app(clock: Clock = utc_now) -> FastAPI:
    """Both demo portals in one process: /portal-a (hydro) and /portal-b (solar and one meter)."""
    app = FastAPI(title="gridowl simulators")
    app.mount("/portal-a", create_portal([plant_owner(generation.HYDRO)], clock))
    portal_b = [plant_owner(generation.SOLAR), meter_owner(consumption.METERS[2])]
    app.mount("/portal-b", create_portal(portal_b, clock))
    return app
