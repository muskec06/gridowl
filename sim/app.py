# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Every simulator in one process: /portal-a (hydro), /portal-b (solar and one meter), /weather."""

from fastapi import FastAPI

from gridowl.core.time import utc_now
from sim.aril.app import Clock, create_portal, meter_owner, plant_owner
from sim.demo import consumption, generation
from sim.openmeteo.app import create_weather


def create_app(clock: Clock = utc_now) -> FastAPI:
    app = FastAPI(title="gridowl simulators")
    app.mount("/portal-a", create_portal([plant_owner(generation.HYDRO)], clock))
    portal_b = [plant_owner(generation.SOLAR), meter_owner(consumption.METERS[2])]
    app.mount("/portal-b", create_portal(portal_b, clock))
    app.mount("/weather", create_weather(clock))
    return app
