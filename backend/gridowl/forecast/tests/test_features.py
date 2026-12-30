# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
import time
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.core.models import User
from gridowl.core.time import day_hours, day_start
from gridowl.forecast import features
from gridowl.forecast.data import issue_features
from gridowl.forecast.models import DayType
from gridowl.metering import readings
from gridowl.metering.models import Meter, MeterReading, Quality, SettlementUnit
from gridowl.metering.portfolio import portfolio
from gridowl.metering.readings import HourValue
from gridowl.settings import Settings
from gridowl.weather.models import WeatherActual, WeatherForecast
from sim.demo import consumption, weather
from sim.demo.seed import seed_master_data

DAY = timedelta(days=1)
FIRST, TARGET = date(2026, 3, 1), date(2026, 4, 10)
ISSUE = day_start(TARGET - DAY) + timedelta(hours=10, minutes=30)


def _inputs(load: pd.Series, known_until: datetime) -> features.Inputs:
    air = weather.archive(day_start(FIRST), day_start(TARGET + DAY))
    types = {FIRST + n * DAY: DayType.NORMAL for n in range(60)}
    return features.make_inputs(load, known_until, air, types, FIRST, TARGET)


def _load() -> pd.Series:
    index = pd.date_range(day_start(FIRST), day_start(TARGET + DAY), freq="h", inclusive="left")
    return pd.Series(np.arange(len(index), dtype=float), index=index)


def test_values_come_from_the_right_hours() -> None:
    load = _load()
    known_until = ISSUE.replace(minute=0) - timedelta(hours=3)
    anchor, hours = features.anchor_of(known_until)
    assert (anchor, hours) == (TARGET - DAY, 7)
    frame = features.build(_inputs(load, known_until), [TARGET], [anchor], hours)
    assert list(frame.index) == day_hours(TARGET)
    row = frame.iloc[5]
    at = load[frame.index[5]]
    assert row["hour"] == 5
    assert (row["load_day_1"], row["load_day_2"]) == (at - 48, at - 72)
    assert (row["load_week_ago"], row["load_2_weeks_ago"]) == (at - 168, at - 336)
    assert row["load_week_mean"] == at - 48 - 3 * 24
    assert (row["load_week_max"], row["load_week_min"]) == (at - 48, at - 48 - 6 * 24)
    midnight = load[day_start(TARGET)]
    assert row["night_before"] == midnight - 48 + 3
    assert row["night"] == pytest.approx(midnight - 24 + 3)
    assert not frame.drop(columns="day_type").isna().any().any()


@pytest.mark.parametrize("late_hours", [3, 11, 35, 60])
def test_nothing_after_the_known_hours_is_used(late_hours: int) -> None:
    load = _load()
    known_until = ISSUE.replace(minute=0) - timedelta(hours=late_hours)
    anchor, hours = features.anchor_of(known_until)
    frame = features.build(_inputs(load, known_until), [TARGET], [anchor], hours)
    changed = load.copy()
    changed[changed.index >= known_until] = 1e6
    again = features.build(_inputs(changed, known_until), [TARGET], [anchor], hours)
    assert features.digest(again) == features.digest(frame)
    changed[changed.index == known_until - timedelta(hours=1)] += 1
    if hours <= features.NIGHT:  # later hours of the anchor day are known but not used
        other = features.build(_inputs(changed, known_until), [TARGET], [anchor], hours)
        assert features.digest(other) != features.digest(frame)
    with pytest.raises(ValueError, match="after the known"):
        features.build(_inputs(load, known_until), [TARGET], [anchor + DAY], hours)


def _rows(frame: pd.DataFrame) -> list[tuple[datetime, dict[str, float]]]:
    stamps = [stamp.to_pydatetime() for stamp in pd.DatetimeIndex(frame.index)]
    values = [{str(name): float(v) for name, v in r.items()} for r in frame.to_dict("records")]
    return list(zip(stamps, values, strict=True))


@pytest.fixture
def unit(session: Session, sign_in: SignIn, settings: Settings) -> SettlementUnit:
    """The demo portfolio with 40 days of readings imported long after, and the weather."""
    user: User = sign_in()
    seed_master_data(session, user, settings)
    start, end = day_start(FIRST), day_start(TARGET + DAY)
    for demo in consumption.METERS:
        meter = session.query(Meter).filter_by(external_id=demo.meter_id).one()
        frame = consumption.consumption(demo.meter_id, start, end)
        values = [
            HourValue(stamp.to_pydatetime(), kwh / 1000, 0.0, Quality.MEASURED)
            for stamp, kwh in zip(
                pd.DatetimeIndex(frame.index), frame["consumption_kwh"], strict=True
            )
        ]
        readings.store(session, meter, values, "excel")
    unit = session.query(SettlementUnit).filter_by(name="Demo Portfolio").one()
    for stamp, row in _rows(weather.archive(start, end)):
        session.add(WeatherActual(site_id=1, hour=stamp, **row))
    for issued in (ISSUE - DAY, ISSUE - timedelta(hours=3)):
        for stamp, row in _rows(weather.forecast(issued, day_start(issued.date()), end)):
            session.add(WeatherForecast(site_id=1, issued_at=issued, hour=stamp, **row))
    session.commit()
    return unit


def test_issue_uses_only_what_was_known(session: Session, unit: SettlementUnit) -> None:
    def digest() -> str:
        session.expire_all()
        return features.digest(issue_features(session, unit, ISSUE, [TARGET]))

    frame = issue_features(session, unit, ISSUE, [TARGET])
    assert not frame.isna().any().any()
    before = digest()

    # later readings, a later correction of an old one, later weather: no change
    due = ISSUE.replace(minute=0) - timedelta(hours=3)
    r, a, f = MeterReading, WeatherActual, WeatherForecast
    session.execute(update(r).where(r.hour >= due).values(consumption_mwh=99.0))
    meter = session.get_one(Meter, 1)
    old_hour = day_start(TARGET - 3 * DAY)
    session.execute(update(r).where(r.hour < due).values(received_at=ISSUE - DAY))
    readings.store(session, meter, [HourValue(old_hour, 50.0, 0.0, Quality.MEASURED)], "excel")
    session.execute(update(a).where(a.hour >= ISSUE - 5 * DAY).values(temperature_2m=60.0))
    row = weather.forecast(ISSUE, day_start(TARGET), day_start(TARGET + DAY)) + 5
    for stamp, values in _rows(row):
        session.add(f(site_id=1, issued_at=ISSUE + timedelta(minutes=1), hour=stamp, **values))
    session.commit()
    assert digest() == before

    # what was known does count
    session.execute(update(r).where(r.hour == old_hour).values(consumption_mwh=5.0))
    session.commit()
    assert digest() != before


def test_a_meter_that_joins_later(session: Session, unit: SettlementUnit) -> None:
    r = MeterReading
    joined = day_start(TARGET - 5 * DAY)
    session.query(r).filter(r.meter_id == 5, r.hour < joined).delete()
    gap = day_start(TARGET - 3 * DAY)
    session.query(r).filter(r.meter_id == 1, r.hour == gap).delete()
    session.commit()
    known = portfolio(session, unit, day_start(FIRST), day_start(TARGET), ISSUE)
    lacking = known.hours[known.hours["mwh"].isna()]
    assert list(lacking.index) == [gap]
    assert known.known_until == ISSUE.replace(minute=0) - timedelta(hours=3)
    assert known.site_ids == [1]


def test_three_years_are_quick() -> None:
    first, last = date(2023, 1, 1), date(2025, 12, 31)
    days = (last - first).days + 1
    index = pd.date_range(day_start(first), periods=days * 24, freq="h")
    air = weather.archive(day_start(first), day_start(last + DAY))
    types = {first + n * DAY: DayType.NORMAL for n in range(days)}
    load = pd.Series(1.0, index=index)
    started = time.perf_counter()
    inputs = features.make_inputs(load, day_start(last + DAY), air, types, first, last)
    targets = [first + n * DAY for n in range(16, days)]
    frame = features.build(inputs, targets, [d - DAY for d in targets], 7)
    assert len(frame) == (days - 16) * 24
    assert time.perf_counter() - started < 5
