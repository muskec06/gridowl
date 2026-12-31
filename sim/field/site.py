# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""A site with energy analysers and the gateway that reads them, with the faults of real ones."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from sim.demo import consumption

HOUR = timedelta(hours=1)
BATCH = 200  # readings


@dataclass
class Analyser:
    """Counts what a demo meter measures. Its counters go on from `began`."""

    meter_id: str
    began: datetime
    start_kwh: float = 48_000.0  # on the counter when it began
    resets: list[datetime] = field(default_factory=list[datetime])  # the counter goes to 0
    replaced: dict[datetime, float] = field(  # another device, with its own count
        default_factory=dict[datetime, float]
    )

    def _used(self, start: datetime, end: datetime) -> float:
        """kWh between two moments; an hour's energy flows evenly."""
        first = start.replace(minute=0, second=0, microsecond=0)
        frame = consumption.consumption(self.meter_id, first, end + HOUR)
        total = 0.0
        for n, kwh in enumerate(frame["consumption_kwh"]):
            hour = first + n * HOUR
            share = (min(end, hour + HOUR) - max(start, hour)) / HOUR
            total += float(kwh) * max(share, 0.0)
        return total

    def energy(self, at: datetime) -> float:
        base, since = self.start_kwh, self.began
        changes = dict.fromkeys(self.resets, 0.0) | self.replaced
        for moment, count in sorted(changes.items()):
            if moment <= at:
                base, since = count, moment
        return round(base + self._used(since, at), 2)

    def values(self, at: datetime) -> dict[str, float | None]:
        """What the device shows at the moment, by the names the gateway gives them."""
        power = self._used(at, at + timedelta(minutes=1)) * 60
        kwh = self.energy(at)
        return {
            "kwh": kwh,
            "kvarh_ind": round(kwh * 0.12, 2),
            "kvarh_cap": round(kwh * 0.03, 2),
            "kw": round(power, 1),
            "volt": round(231 + 4 * (at.minute % 7 - 3) / 3, 1),
            "pf": 0.99,
        }


Post = Callable[[dict[str, Any]], int]  # sends a batch, returns the HTTP status


@dataclass
class Gateway:
    """Reads the analysers, keeps what could not be sent and sends it later in order."""

    analysers: dict[str, Analyser]  # by the name put before their values
    post: Post
    clock_off: timedelta = timedelta()  # its clock is ahead by this
    line: bool = True
    twice: bool = False  # the answer gets lost, so every batch is sent again
    newest_first: bool = False
    kept: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])

    def read(self, now: datetime, broken: tuple[str, ...] = ()) -> None:
        values: dict[str, float | None] = {}
        for name, analyser in self.analysers.items():
            for tag, value in analyser.values(now).items():
                values[f"{name}.{tag}"] = None if name in broken else value
        self.kept.append({"at": (now + self.clock_off).isoformat(), "values": values})

    def send(self, now: datetime) -> bool:
        """True when nothing is left to send."""
        while self.line and self.kept:
            part = self.kept[-BATCH:] if self.newest_first else self.kept[:BATCH]
            batch = {"sent_at": (now + self.clock_off).isoformat(), "readings": part}
            if self.twice:
                self.post(batch)
            answer = self.post(batch)
            if answer == 401 or answer == 429 or answer >= 500:
                return False  # it may be taken later
            self.kept = self.kept[: -len(part)] if self.newest_first else self.kept[len(part) :]
        return not self.kept
