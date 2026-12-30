# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Application factory."""

from fastapi import FastAPI

from gridowl import __version__
from gridowl.core.api import router as core_router
from gridowl.core.db import make_engine, make_session_factory
from gridowl.settings import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(
        title="gridowl",
        version=__version__,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.settings = settings
    app.state.session_factory = make_session_factory(make_engine(settings.database_url))
    app.include_router(core_router, prefix="/api")
    return app
