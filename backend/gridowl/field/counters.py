# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Energy from counters: the difference of two readings, spread over the quarters between them.

Works on plain lists; energy.py reads and stores."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from enum import StrEnum
from itertools import pairwise
from statistics import median

QUARTER = timedelta(minutes=15)
HOUR = timedelta(hours=1)
CLOSE = timedelta(minutes=20)  # readings this near give a quarter its own energy
BRIDGED = HOUR  # an unknown stretch up to this takes the power beside it
_ENOUGH = 5  # stretches before their middle says what is usual


class EventKind(StrEnum):
    OVERFLOW = "overflow"  # past its last digit, back to zero; nothing is lost
    RESET = "reset"  # began again near zero
    REPLACED = "replaced"  # a count that does not follow from the one before


@dataclass(frozen=True)
class Sample:
    at: datetime
    count: float  # as sent, without the multiplier


@dataclass(frozen=True)
class Event:
    at: datetime  # of the first reading after it
    kind: EventKind
    before: float
    after: float


@dataclass(frozen=True)
class Stretch:
    """Between two readings. `kwh` is None where nothing can be said."""

    start: datetime
    end: datetime
    kwh: float | None
    estimated: bool = False

    @property
    def hours(self) -> float:
        return (self.end - self.start) / HOUR

    @property
    def power(self) -> float | None:
        return None if self.kwh is None else self.kwh / self.hours


@dataclass(frozen=True)
class Quarter:
    start: datetime
    kwh: float
    estimated: bool
    spread_minutes: int  # distance of the readings that it was cut out of


def _ceiling(samples: Sequence[Sample], factor: Callable[[datetime], float], most: float) -> float:
    """kW that no stretch passes: ten times the highest hour so far, or far above the usual.
    The second lets a wrong multiplier through, so that the comparison with OSOS shows it."""
    powers = [
        (b.count - a.count) * factor(a.at) / ((b.at - a.at) / HOUR)
        for a, b in pairwise(samples)
        if b.count > a.count
    ]
    usual = median(powers) if len(powers) >= _ENOUGH else 0.0
    return max(10 * most, 20 * usual) or float("inf")


def _step(a: Sample, b: Sample, by: float, ceiling: float) -> tuple[Stretch, Event | None]:
    known = Stretch(a.at, b.at, None)

    def likely(count: float) -> bool:
        return count * by / known.hours <= ceiling

    grown = b.count - a.count
    if grown >= 0:
        if likely(grown):
            return replace(known, kwh=grown * by), None
        return known, Event(b.at, EventKind.REPLACED, a.count, b.count)
    full = 10.0
    while full <= a.count:
        full *= 10
    if a.count > 0.9 * full and likely(full + grown):
        return replace(known, kwh=(full + grown) * by), Event(
            b.at, EventKind.OVERFLOW, a.count, b.count
        )
    if b.count >= 0 and likely(b.count):
        # what it counted before it began again is lost
        return replace(known, kwh=b.count * by, estimated=True), Event(
            b.at, EventKind.RESET, a.count, b.count
        )
    return known, Event(b.at, EventKind.REPLACED, a.count, b.count)


def stretches(
    samples: Sequence[Sample], factor: Callable[[datetime], float], most: float = 0.0
) -> tuple[list[Stretch], list[Event]]:
    """`samples` in order of time; `most` is the highest hour known of the meter in kWh."""
    ceiling = _ceiling(samples, factor, most)
    found: list[Stretch] = []
    events: list[Event] = []
    for a, b in pairwise(samples):
        stretch, event = _step(a, b, factor(a.at), ceiling)
        found.append(stretch)
        if event:
            events.append(event)
    for i, stretch in enumerate(found):
        unsure = stretch.kwh is None or stretch.estimated
        if not unsure or stretch.end - stretch.start > BRIDGED:
            continue
        beside = [
            other.power
            for other in found[max(i - 1, 0) : i] + found[i + 1 : i + 2]
            if other.power is not None and not other.estimated
        ]
        if beside:
            kwh = sum(beside) / len(beside) * stretch.hours
            found[i] = replace(stretch, kwh=max(kwh, stretch.kwh or 0.0), estimated=True)
    return found, events


def floor(at: datetime, step: timedelta = QUARTER) -> datetime:
    midnight = at.replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight + (at - midnight) // step * step


def quarters(found: Sequence[Stretch]) -> list[Quarter]:
    """The quarters that are known from their first to their last second."""
    kwh: dict[datetime, float] = {}
    covered: dict[datetime, timedelta] = {}
    longest: dict[datetime, timedelta] = {}
    guessed: set[datetime] = set()
    for stretch in found:
        if stretch.kwh is None:
            continue
        length = stretch.end - stretch.start
        start = floor(stretch.start)
        while start < stretch.end:
            part = min(stretch.end, start + QUARTER) - max(stretch.start, start)
            kwh[start] = kwh.get(start, 0.0) + stretch.kwh * (part / length)
            covered[start] = covered.get(start, timedelta()) + part
            longest[start] = max(longest.get(start, timedelta()), length)
            if stretch.estimated or length > CLOSE:
                guessed.add(start)
            start += QUARTER
    return [
        Quarter(start, kwh[start], start in guessed, round(longest[start].total_seconds() / 60))
        for start in sorted(kwh)
        if covered[start] == QUARTER
    ]
