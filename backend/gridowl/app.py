# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Application factory."""

from fastapi import APIRouter, Depends, FastAPI

from gridowl import __version__
from gridowl.connectors import api as connectors_api
from gridowl.core import api as core_api
from gridowl.core import errors, export
from gridowl.core.auth import LoginThrottle, current_user
from gridowl.core.db import make_engine, make_session_factory
from gridowl.core.spa import mount_frontend
from gridowl.metering import api as metering_api
from gridowl.settings import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    development = settings.environment == "development"
    app = FastAPI(
        title="gridowl",
        version=__version__,
        docs_url="/api/docs" if development else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if development else None,
    )
    app.state.settings = settings
    app.state.session_factory = make_session_factory(make_engine(settings.database_url))
    app.state.login_throttle = LoginThrottle()

    errors.install(app)

    app.include_router(core_api.public_router, prefix="/api")
    # everything registered here needs a signed-in user
    protected = APIRouter(prefix="/api", dependencies=[Depends(current_user)])
    for router in (core_api.router, export.router, metering_api.router, connectors_api.router):
        protected.include_router(router)
    app.include_router(protected)

    mount_frontend(app, settings.frontend_dir)
    return app
