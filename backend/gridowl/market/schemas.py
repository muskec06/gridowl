# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Response bodies of the market endpoints."""

from datetime import date, datetime
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from gridowl.connectors.base import SystemDirection
from gridowl.market.models import ParameterKind
from gridowl.market.parameters import SHARES


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class MarketHourOut(_Out):
    hour: datetime
    ptf: float | None
    ptf_final: bool
    smf: float | None
    direction: SystemDirection | None
    operator_smf: float | None
    operator_differs: bool


class MeanOut(_Out):
    value: float | None
    hours: int


class MarketDayOut(_Out):
    hours: list[MarketHourOut]
    ptf_month: MeanOut
    smf_month: MeanOut


class ParameterIn(BaseModel):
    kind: ParameterKind
    valid_from: date
    value: Annotated[float, Field(ge=0, le=1_000_000, allow_inf_nan=False)]
    source: Annotated[str, Field(min_length=1, max_length=200)]

    @model_validator(mode="after")
    def _share(self) -> Self:
        if self.kind in SHARES and self.value >= 1:
            raise ValueError("a share is below 1")
        return self


class ParameterOut(_Out):
    id: int | None  # None: came with gridowl
    kind: ParameterKind
    valid_from: date
    value: float
    source: str
    in_force: bool  # today
    upcoming: bool
    removable: bool
