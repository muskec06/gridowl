# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Application factory."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI
from fastapi.concurrency import run_in_threadpool

from gridowl import __version__
from gridowl.backup import api as backup_api
from gridowl.backup import service as backup
from gridowl.backup.keeper import Keeper
from gridowl.connectors import api as connectors_api
from gridowl.core import api as core_api
from gridowl.core import audit_api, errors, export
from gridowl.core.auth import LoginThrottle, current_user
from gridowl.core.db import make_engine, make_session_factory
from gridowl.core.headers import SecurityHeaders
from gridowl.core.logs import RequestLog
from gridowl.core.spa import mount_frontend
from gridowl.core.time import utc_now
from gridowl.field import api as field_api
from gridowl.field import intake as field_intake
from gridowl.forecast import api as forecast_api
from gridowl.generation import api as generation_api
from gridowl.job_kinds import JOB_KINDS
from gridowl.jobs import api as jobs_api
from gridowl.jobs.scheduler import Scheduler
from gridowl.market import api as market_api
from gridowl.metering import api as metering_api
from gridowl.notify import api as notify_api
from gridowl.notify.watcher import Watcher
from gridowl.offers import api as offers_api
from gridowl.offers import given_api, sending_api
from gridowl.schedules import api as schedules_api
from gridowl.settings import Settings, get_settings
from gridowl.settlement import api as settlement_api
from gridowl.system import api as system_api
from gridowl.weather import api as weather_api


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncGenerator[None]:
    workers: dict[str, Scheduler | Watcher | Keeper] = app.state.workers
    for worker in workers.values():
        worker.start()
    yield
    for worker in workers.values():
        await run_in_threadpool(worker.stop)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    development = settings.environment == "development"
    app = FastAPI(
        title="gridowl",
        version=__version__,
        docs_url="/api/docs" if development else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if development else None,
        lifespan=_lifespan,
    )
    app.state.settings = settings
    factory = make_session_factory(make_engine(settings.database_url))
    app.state.session_factory = factory
    app.state.scheduler = (
        Scheduler(factory, JOB_KINDS, settings) if settings.scheduler_enabled else None
    )
    app.state.keeper = (
        Keeper(settings) if settings.scheduler_enabled and backup.possible(settings) else None
    )
    workers: dict[str, Scheduler | Watcher | Keeper | None] = {
        "jobs": app.state.scheduler,
        "backups": app.state.keeper,
    }
    if app.state.scheduler:
        workers["notifications"] = Watcher(factory, settings)
    app.state.workers = {name: worker for name, worker in workers.items() if worker}
    app.state.job_kinds = JOB_KINDS
    app.state.login_throttle = LoginThrottle()
    # an address may stand for a whole office, so it has more tries
    app.state.address_throttle = LoginThrottle(limit=50)

    app.state.field_throttle = field_intake.Throttle()
    app.state.started_at = utc_now()
    errors.install(app)
    app.add_middleware(RequestLog)
    app.add_middleware(SecurityHeaders, production=not development)

    app.include_router(core_api.public_router, prefix="/api")
    app.include_router(core_api.own_router, prefix="/api")
    app.include_router(field_api.device_router, prefix="/api")
    # everything registered here needs a signed-in user
    protected = APIRouter(prefix="/api", dependencies=[Depends(current_user)])
    for router in (
        core_api.router,
        audit_api.router,
        export.router,
        metering_api.router,
        connectors_api.router,
        weather_api.router,
        forecast_api.router,
        offers_api.router,
        sending_api.router,
        given_api.router,
        field_api.router,
        generation_api.router,
        schedules_api.router,
        settlement_api.router,
        market_api.router,
        notify_api.router,
        backup_api.router,
        system_api.router,
        jobs_api.router,
    ):
        protected.include_router(router)
    app.include_router(protected)

    mount_frontend(app, settings.frontend_dir)
    return app
