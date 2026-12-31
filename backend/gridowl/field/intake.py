# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Taking what a gateway sends. A batch may come twice, late or out of order: the channel and the
time of a value decide, not its arrival."""

from collections import Counter, defaultdict, deque
from datetime import datetime, timedelta
from enum import StrEnum
from time import monotonic
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, Field, FiniteFloat
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.core.auth import token_hash
from gridowl.core.errors import Problem
from gridowl.core.models import Organization
from gridowl.field import energy
from gridowl.field.models import Channel, Gateway, RawValue

MAX_BYTES = 1_000_000
MAX_READINGS = 1000
MAX_VALUES = 20_000
MAX_CHANNELS = 200  # of one gateway
CLOCK_LIMIT = timedelta(minutes=1)

Tag = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[\w .:/-]+$")]


class Reading(BaseModel):
    at: AwareDatetime
    values: dict[Tag, FiniteFloat | None]  # None: the device could not read it


class Batch(BaseModel):
    sent_at: AwareDatetime  # of this attempt, by the clock of the gateway
    readings: list[Reading] = Field(max_length=MAX_READINGS)


class Refusal(StrEnum):
    NO_VALUE = "no_value"
    FUTURE = "future"
    TOO_OLD = "too_old"
    DIFFERENT = "different"  # another value is stored for that time
    TOO_MANY_CHANNELS = "too_many_channels"


class Answer(BaseModel):
    """Every value is counted once. What is refused must not be sent again."""

    stored: int
    known: int
    refused: dict[Refusal, int]
    clock_off_seconds: float
    received_at: datetime


class Throttle:
    """At most `limit` batches of a gateway in a sliding window (one process, D-005)."""

    def __init__(self, limit: int = 120, window_seconds: float = 60) -> None:
        self.limit = limit
        self.window = window_seconds
        self._seen: defaultdict[int, deque[float]] = defaultdict(deque)

    def allows(self, gateway_id: int) -> bool:
        seen, now = self._seen[gateway_id], monotonic()
        while seen and seen[0] < now - self.window:
            seen.popleft()
        if len(seen) >= self.limit:
            return False
        seen.append(now)
        return True


def gateway_of(session: Session, key: str) -> Gateway | None:
    query = (
        select(Gateway)
        .join(Organization, Organization.id == Gateway.organization_id)
        .where(Gateway.key_hash == token_hash(key), Organization.active)
    )
    return session.scalar(query)


def take(
    session: Session, gateway: Gateway, batch: Batch, now: datetime, keep: timedelta
) -> Answer:
    """Store what is new. The caller commits."""
    if sum(len(reading.values) for reading in batch.readings) > MAX_VALUES:
        raise Problem("batch_too_large", f"more than {MAX_VALUES} values", status=413)
    # one batch of a gateway at a time, so that the same one sent twice at once is stored once
    session.refresh(gateway, with_for_update=True)
    off = batch.sent_at - now
    timed = abs(off) <= CLOCK_LIMIT
    gateway.last_seen_at = now
    gateway.clock_off_seconds = seconds = round(off.total_seconds(), 1)

    refused: Counter[Refusal] = Counter()
    channels = {channel.tag: channel for channel in gateway.channels}
    wanted: list[tuple[Channel, datetime, float]] = []
    for reading in batch.readings:
        late = Refusal.FUTURE if reading.at > now + CLOCK_LIMIT else None
        late = Refusal.TOO_OLD if reading.at < now - keep else late
        for tag, value in reading.values.items():
            if late or value is None:
                refused[late or Refusal.NO_VALUE] += 1
                continue
            channel = channels.get(tag)
            if channel is None:
                if len(channels) >= MAX_CHANNELS:
                    refused[Refusal.TOO_MANY_CHANNELS] += 1
                    continue
                channel = channels[tag] = Channel(
                    organization_id=gateway.organization_id, tag=tag, multiplier=1.0
                )
                gateway.channels.append(channel)
            wanted.append((channel, reading.at, value))
    session.flush()  # new channels get their ids

    query = select(RawValue).where(
        RawValue.channel_id.in_({channel.id for channel, _, _ in wanted}),
        RawValue.at.in_({at for _, at, _ in wanted}),
    )
    there = {(row.channel_id, row.at): row for row in session.scalars(query)} if wanted else {}
    stored = known = 0
    fresh: defaultdict[int, list[datetime]] = defaultdict(list)  # by channel
    for channel, at, value in wanted:
        row = there.get((channel.id, at))
        if row is None:
            row = there[channel.id, at] = RawValue(
                channel_id=channel.id, at=at, value=value, timed=timed
            )
            session.add(row)
            stored += 1
        elif timed and not row.timed:  # what a wrong clock wrote there gives way
            row.value, row.timed = value, True
            stored += 1
        elif row.value == value:
            known += 1
            continue
        else:
            refused[Refusal.DIFFERENT] += 1
            continue
        if timed:
            fresh[channel.id].append(at)
        if channel.last_at is None or at >= channel.last_at:
            channel.last_at, channel.last_value = at, value
    session.flush()
    for channel_id, times in fresh.items():
        channel = next(c for c in gateway.channels if c.id == channel_id)
        energy.refresh(session, channel, min(times), max(times))
    return Answer(
        stored=stored,
        known=known,
        refused=dict(refused),
        clock_off_seconds=seconds,
        received_at=now,
    )
