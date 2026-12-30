# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Schedules as people write them: local times of every day, "06:30, 09:15" or "*:20".

"*:20" means every hour at 20 minutes past.
"""

import re
from datetime import datetime, time, timedelta

from gridowl.core.errors import Problem
from gridowl.core.time import MARKET_TZ, to_utc

_ENTRY = re.compile(r"^(\*|\d{1,2}):(\d{2})$")


def parse(text: str) -> list[time]:
    """All run times of a day, in order."""
    times: set[time] = set()
    for entry in text.split(","):
        match = _ENTRY.match(entry.strip())
        if match is None or int(match[2]) > 59 or (match[1] != "*" and int(match[1]) > 23):
            raise Problem("bad_schedule", "not a list of times", status=422, field="schedule")
        hours = range(24) if match[1] == "*" else [int(match[1])]
        times.update(time(hour, int(match[2])) for hour in hours)
    return sorted(times)


def _around(text: str, moment: datetime) -> list[datetime]:
    today = moment.astimezone(MARKET_TZ).date()
    return [
        to_utc(datetime.combine(today + timedelta(days=offset), at, MARKET_TZ))
        for offset in (-1, 0, 1)
        for at in parse(text)
    ]


def latest(text: str, now: datetime) -> datetime:
    """The newest planned time that is not after `now`."""
    return max(t for t in _around(text, now) if t <= now)


def following(text: str, now: datetime) -> datetime:
    """The next planned time after `now`."""
    return min(t for t in _around(text, now) if t > now)
