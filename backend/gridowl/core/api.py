# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Core endpoints."""

from fastapi import APIRouter
from pydantic import BaseModel

from gridowl import __version__

router = APIRouter(tags=["core"])


class Health(BaseModel):
    status: str
    version: str


@router.get("/health")
def health() -> Health:
    return Health(status="ok", version=__version__)
