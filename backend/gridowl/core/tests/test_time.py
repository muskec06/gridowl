# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import UTC, date, datetime

import pytest

from gridowl.core.time import day_hours, day_start, market_day_period, to_utc


def test_market_day_starts_at_local_midnight() -> None:
    assert day_start(date(2026, 7, 1)) == datetime(2026, 6, 30, 21, tzinfo=UTC)


def test_periods_round_trip() -> None:
    day = date(2026, 1, 15)
    hours = day_hours(day)
    assert [market_day_period(h) for h in hours] == [(day, p) for p in range(1, 25)]


def test_naive_datetime_is_rejected() -> None:
    with pytest.raises(ValueError, match="naive"):
        to_utc(datetime(2026, 1, 1))  # noqa: DTZ001
