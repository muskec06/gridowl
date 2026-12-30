# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""What a job kind is. Modules define kinds; job_kinds.py lists them for the application."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

from sqlalchemy.orm import Session

from gridowl.core.models import User
from gridowl.core.time import MARKET_TZ, utc_now
from gridowl.settings import Settings


@dataclass
class JobContext:
    """What a job function gets, and where it reports."""

    session: Session
    settings: Settings
    organization_id: int
    day: date  # market day the run is about
    now: datetime
    backfill: bool  # only this day, on request
    parameters: Mapping[str, Any]
    user: User | None = None
    error: str | None = None
    lines: list[str] = field(default_factory=list[str])

    def log(self, text: str) -> None:
        self.lines.append(f"{utc_now().astimezone(MARKET_TZ):%H:%M:%S} {text}")

    def fail(self, code: str, text: str) -> None:
        """Mark the run as failed and go on; the first code is shown."""
        self.error = self.error or code
        self.log(f"FAILED {text}")


JobFunction = Callable[[JobContext], dict[str, int]]


@dataclass(frozen=True)
class JobKind:
    name: str
    function: JobFunction
    schedule: str
    parameters: dict[str, Any] = field(default_factory=dict[str, Any])
    by_day: bool = True  # a past day can be done again (backfill)
