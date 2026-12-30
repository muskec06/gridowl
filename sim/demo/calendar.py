# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Public holidays that shape the demo consumption (the app has its own calendar)."""

from datetime import date

FIXED = {(1, 1), (4, 23), (5, 1), (5, 19), (7, 15), (8, 30), (10, 29)}
# first day and length of the two religious holidays
MOVING = [
    (date(2023, 4, 21), 3),
    (date(2023, 6, 28), 4),
    (date(2024, 4, 10), 3),
    (date(2024, 6, 16), 4),
    (date(2025, 3, 30), 3),
    (date(2025, 6, 6), 4),
    (date(2026, 3, 20), 3),
    (date(2026, 5, 27), 4),
    (date(2027, 3, 9), 3),
    (date(2027, 5, 16), 4),
    (date(2028, 2, 26), 3),
    (date(2028, 5, 5), 4),
]


def opening_share(day: date) -> float:
    """How much of a normal day's business happens: 1 = normal, 0.1 = nearly closed."""
    for first, length in MOVING:
        offset = (day - first).days
        if offset == 0:
            return 0.1
        if 0 < offset < length:
            return 0.7
        if offset == -1:
            return 0.85
    if (day.month, day.day) == (1, 1):
        return 0.6
    if (day.month, day.day) in FIXED:
        return 0.95
    return 1.0


def is_weekend(day: date) -> bool:
    return day.weekday() >= 5
