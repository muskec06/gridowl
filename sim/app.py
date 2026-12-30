# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Every simulator in one process: /portal-a (hydro), /portal-b (solar and one meter), /weather,
/cas (sign-in to EPİAŞ), /gop-servis (day-ahead offers), /tpys (schedules), /transparency (prices),
and a mail server on its own port, whose messages are shown at /mail/messages."""

import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from gridowl.core.time import utc_now
from sim.aril.app import Clock, create_portal, meter_owner, plant_owner
from sim.cas.app import CasSimulator
from sim.demo import consumption, generation
from sim.epys.app import EpysSimulator
from sim.gop.app import GopSimulator
from sim.mail.server import KeptMessage, MailSimulator
from sim.openmeteo.app import create_weather
from sim.tpys.app import TpysSimulator
from sim.transparency.app import create_transparency


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncGenerator[None]:
    with MailSimulator(int(os.environ.get("SIM_MAIL_PORT", "8125"))) as mail:
        app.state.mail = mail
        yield


def create_app(clock: Clock = utc_now) -> FastAPI:
    app = FastAPI(title="gridowl simulators", lifespan=_lifespan)

    @app.get("/mail/messages")
    def kept_mail() -> list[KeptMessage]:  # pyright: ignore[reportUnusedFunction]
        mail: MailSimulator = app.state.mail
        return list(mail.messages)

    app.mount("/portal-a", create_portal([plant_owner(generation.HYDRO)], clock))
    portal_b = [plant_owner(generation.SOLAR), meter_owner(consumption.METERS[2])]
    app.mount("/portal-b", create_portal(portal_b, clock))
    app.mount("/weather", create_weather(clock))
    cas = CasSimulator(clock)
    app.mount("/cas", cas.app)
    gop = app.state.gop = GopSimulator(cas, clock)
    app.mount("/gop-servis", gop.app)
    epys = app.state.epys = EpysSimulator(cas, clock)
    app.mount("/epys", epys.app)
    tpys = app.state.tpys = TpysSimulator(clock)
    app.mount("/tpys", tpys.app)
    app.mount("/transparency", create_transparency(cas, clock))
    return app
