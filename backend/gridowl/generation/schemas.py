# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Request and response bodies of the generation endpoints."""

from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field

from gridowl.core.time import to_utc
from gridowl.generation.models import OutageReason

Instant = Annotated[AwareDatetime, AfterValidator(to_utc)]


class OutageIn(BaseModel):
    plant_id: int
    start_at: Instant
    end_at: Instant | None = None
    available_mw: float = Field(default=0.0, ge=0)
    reason: OutageReason
    note: str | None = Field(default=None, max_length=500)
    withdrawn: bool = False


class OutageOut(OutageIn):
    model_config = ConfigDict(from_attributes=True)

    id: int


class AvailableOut(BaseModel):
    start: datetime
    mw: float
