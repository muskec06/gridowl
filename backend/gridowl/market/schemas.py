# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Response bodies of the market endpoints."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from gridowl.connectors.base import SystemDirection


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
