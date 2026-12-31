# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import UTC, datetime, timedelta

import pytest

from gridowl.field.counters import EventKind, Quarter, Sample, quarters, stretches

T0 = datetime(2026, 3, 10, 10, tzinfo=UTC)


def _made(
    *points: tuple[float, float], by: float = 1, most: float = 0
) -> tuple[list[Quarter], list[EventKind]]:
    """From minutes after T0 and counts."""
    samples = [Sample(T0 + timedelta(minutes=m), count) for m, count in points]
    found, events = stretches(samples, lambda _: by, most)
    return quarters(found), [event.kind for event in events]


def test_a_border_between_two_near_readings_is_cut_in_time() -> None:
    made, events = _made((-5, 100), (10, 115), (25, 145), (40, 160))
    assert events == []
    # 0-10: 10 of 15 minutes of 15 kWh; 10-15: 5 of 15 minutes of 30 kWh
    assert [(q.start, q.kwh, q.estimated) for q in made] == [
        (T0, pytest.approx(20), False),
        (T0 + timedelta(minutes=15), pytest.approx(25), False),
    ]


def test_a_long_silence_keeps_its_sum() -> None:
    made, _ = _made((0, 0), (15, 10), (75, 90), (90, 100), by=2)
    assert sum(q.kwh for q in made) == pytest.approx(200)
    assert [q.estimated for q in made] == [False, True, True, True, True, False]
    assert made[1].spread_minutes == 60


def test_past_the_last_digit() -> None:
    made, events = _made((0, 99_990), (15, 99_996), (30, 4), (45, 12))
    assert events == [EventKind.OVERFLOW]
    assert [q.kwh for q in made] == [pytest.approx(6), pytest.approx(8), pytest.approx(8)]
    assert not any(q.estimated for q in made)


def test_a_reset_takes_the_power_beside_it() -> None:
    made, events = _made((0, 500), (15, 510), (30, 2), (45, 12), most=40)
    assert events == [EventKind.RESET]
    assert [(q.kwh, q.estimated) for q in made] == [(10, False), (10, True), (10, False)]


@pytest.mark.parametrize("count", [70_000, 300])
def test_another_meter_with_its_own_count(count: float) -> None:
    made, events = _made((0, 5000), (15, 5010), (30, count), (45, count + 14), most=40)
    assert events == [EventKind.REPLACED]
    assert [(q.kwh, q.estimated) for q in made] == [(10, False), (12, True), (14, False)]


def test_a_change_in_a_long_silence_leaves_a_gap() -> None:
    made, events = _made((0, 5000), (15, 5010), (135, 300_000), (150, 300_010), most=40)
    assert events == [EventKind.REPLACED]
    assert [q.start for q in made] == [T0, T0 + timedelta(minutes=135)]


def test_a_quarter_that_began_before_the_first_reading_is_left_out() -> None:
    assert _made((5, 0), (14, 9), (29, 24))[0] == []
    assert _made((0, 5))[0] == []
