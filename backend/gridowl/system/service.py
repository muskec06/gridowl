# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""How the installation itself is doing: disk, and data that stopped coming."""

import shutil
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from gridowl.connectors import service as connectors
from gridowl.market import service as market
from gridowl.market.models import Series
from gridowl.settings import Settings
from gridowl.weather import service as weather


@dataclass(frozen=True)
class Disk:
    total: int
    free: int

    @property
    def tight(self) -> bool:
        """Less than a twentieth or than 2 GB: time to act, before writes fail."""
        return self.free < max(self.total / 20, 2 * 1024**3)


def disks(settings: Settings) -> list[Disk]:
    """The disks gridowl writes to, each once."""
    found: dict[int, Disk] = {}
    for place in (settings.model_dir, settings.backup_dir):
        if place is None:
            continue
        there: Path = next(p for p in (place, *place.parents) if p.exists())
        usage = shutil.disk_usage(there)
        found[there.stat().st_dev] = Disk(usage.total, usage.free)
    return list(found.values())


@dataclass(frozen=True)
class Source:
    """A service that the whole installation reads."""

    name: str
    on: bool
    newest: datetime | None  # until when, or from when, the newest data is
    silent: bool


# by when new data must have come: tomorrow's prices are there in the afternoon, so a price for
# this hour is never missing; the others are published with some hours of delay
type _Reads = tuple[Callable[[Settings], bool], Callable[[Session], datetime | None], int]
_SOURCES: dict[str, _Reads] = {
    "ptf": (connectors.has_market_data, lambda s: market.newest(s, Series.PTF), 1),
    "smf": (connectors.has_market_data, lambda s: market.newest(s, Series.SMF), 48),
    "weather": (connectors.has_weather, weather.newest_issue, 26),
}


def sources(session: Session, settings: Settings, now: datetime) -> list[Source]:
    found: list[Source] = []
    for name, (is_on, newest_of, hours) in _SOURCES.items():
        on = is_on(settings)
        newest = newest_of(session)
        # before the first data there is nothing to miss; a job that fails is told anyway
        silent = on and newest is not None and now - newest > timedelta(hours=hours)
        found.append(Source(name, on, newest, silent))
    return found
