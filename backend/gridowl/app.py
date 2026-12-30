# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Application factory."""

from fastapi import FastAPI

from gridowl import __version__
from gridowl.core.api import router as core_router


def create_app() -> FastAPI:
    app = FastAPI(
        title="gridowl",
        version=__version__,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.include_router(core_router, prefix="/api")
    return app
