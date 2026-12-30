# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""UTC storage, Europe/Istanbul display. A market day is 24 local hours."""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

MARKET_TZ = ZoneInfo("Europe/Istanbul")


def utc_now() -> datetime:
    return datetime.now(UTC)


def to_utc(value: datetime) -> datetime:
    """Convert an aware datetime to UTC; a naive one is a programming error."""
    if value.tzinfo is None:
        raise ValueError("naive datetime")
    return value.astimezone(UTC)


def market_today() -> date:
    return datetime.now(MARKET_TZ).date()


def day_start(day: date) -> datetime:
    """Start of the local market day, as UTC."""
    return datetime.combine(day, time(), MARKET_TZ).astimezone(UTC)


def day_hours(day: date) -> list[datetime]:
    """UTC starts of periods 1..24 of a market day."""
    start = day_start(day)
    return [start + timedelta(hours=h) for h in range(24)]


def market_day_period(instant: datetime) -> tuple[date, int]:
    """Market day and period (1..24) that contain an instant."""
    local = to_utc(instant).astimezone(MARKET_TZ)
    return local.date(), local.hour + 1


def next_month(month: date) -> date:
    """First day of the month after the one that holds the day."""
    return (month.replace(day=1) + timedelta(days=32)).replace(day=1)
