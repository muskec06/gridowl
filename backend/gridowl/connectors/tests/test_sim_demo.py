# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest
from openpyxl import load_workbook

from gridowl.core.time import day_start, market_day_period
from sim.demo import consumption, excel, generation, weather
from sim.demo.clock import hours_until

START, END = datetime(2025, 1, 1, tzinfo=UTC), datetime(2026, 1, 1, tzinfo=UTC)
MALL = consumption.METERS[0].meter_id


def hours_local(data: Any) -> Any:
    return pd.DatetimeIndex(data.index).tz_convert("Europe/Istanbul").hour


def by_local_hour(series: Any) -> Any:
    return series.groupby(hours_local(series))


def test_a_longer_range_keeps_the_earlier_hours() -> None:
    short = weather._archive(date(2023, 3, 1))  # pyright: ignore[reportPrivateUsage]
    long = weather._archive(date(2023, 6, 1))  # pyright: ignore[reportPrivateUsage]
    pd.testing.assert_frame_equal(short, long.iloc[: len(short)], check_freq=False)


def test_weather_is_physical() -> None:
    air = weather.archive(START, END)
    assert list(air.columns) == weather.VARIABLES
    assert not air.isna().any().any()
    assert air["relative_humidity_2m"].between(0, 100).all()
    assert (air["dew_point_2m"] <= air["temperature_2m"] + 0.2).all()
    by_hour: Any = by_local_hour(air["temperature_2m"]).mean()
    assert int(by_hour.to_numpy().argmax()) == 15


def test_a_newer_forecast_is_better() -> None:
    def error(lead_days: int) -> float:
        errors: list[float] = []
        for i in range(60):
            start = day_start(date(2025, 6, 1) + timedelta(days=i))
            end = start + timedelta(days=1)
            predicted = weather.forecast(start - timedelta(days=lead_days, hours=-9), start, end)
            actual = weather.archive(start, end)
            gap = (predicted["temperature_2m"] - actual["temperature_2m"]).abs()
            errors.append(float(gap.mean()))
        return float(np.mean(errors))

    assert 0.3 < error(1) < error(5) < 3


def test_consumption_has_the_expected_shape() -> None:
    load = consumption.consumption(MALL, START, END)["consumption_kwh"]
    air = weather.archive(START, END)["temperature_2m"]
    assert len(load) == 8760
    assert load.min() > 0
    by_hour: Any = by_local_hour(load).mean()
    assert by_hour[14] > 2 * by_hour[4]
    # U shape: mild weather needs least
    midday = hours_local(load) == 14
    mild = load[midday & air.between(14, 20)].mean()
    assert load[midday & (air > 28)].mean() > 1.1 * mild
    assert load[midday & (air < 3)].mean() > 1.1 * mild


def test_first_day_of_a_religious_holiday_is_low() -> None:
    def day_total(day: date) -> float:
        start = day_start(day)
        frame = consumption.consumption(MALL, start, start + timedelta(days=1))
        return float(frame["consumption_kwh"].sum())

    assert day_total(date(2025, 6, 6)) < 0.6 * day_total(date(2025, 5, 30))


def test_some_readings_arrive_late() -> None:
    now = datetime(2025, 9, 1, tzinfo=UTC)
    start = now - timedelta(days=200)
    delays = {
        consumption.arrival_delay(m.meter_id, date(2025, 1, 1) + timedelta(days=i))
        for m in consumption.METERS
        for i in range(120)
    }
    assert consumption.USUAL_DELAY in delays
    assert max(delays) >= timedelta(hours=20)
    seen = consumption.arrived(MALL, start, now + timedelta(days=5), now)
    assert seen.index.max() <= pd.Timestamp(now - timedelta(hours=3))


def test_plants_stay_within_their_capacity() -> None:
    for plant in generation.PLANTS:
        output = generation.generation(plant.plant_id, START, END)["generation_kwh"]
        assert output.min() == 0
        assert 0.5 * plant.capacity_kw < output.max() <= plant.capacity_kw
    solar = generation.generation(generation.SOLAR.plant_id, START, END)["generation_kwh"]
    assert float(by_local_hour(solar).max()[1]) == 0


def test_market_days_have_24_hours() -> None:
    index = hours_until(date(2023, 1, 31))
    assert len(index) == 31 * 24
    assert market_day_period(index[0].to_pydatetime()) == (date(2023, 1, 1), 1)


@pytest.mark.parametrize("language", ["en", "tr"])
def test_monthly_workbook(tmp_path: Path, language: str) -> None:
    now = datetime(2025, 5, 10, 6, tzinfo=UTC)
    path = excel.write_month(tmp_path, MALL, 2025, 5, now, language)
    assert path.name == f"OSF_May_2025_{MALL}.xlsx"
    sheet = load_workbook(path, read_only=True).worksheets[0]
    rows = list(sheet.iter_rows(values_only=True))
    assert rows[0] == tuple(excel.HEADERS[language])
    assert len(rows) == 1 + 31 * 24
    assert rows[1][:2] == ("00-01", 1)
    assert rows[24][:2] == ("23-00", 1)
    expected = consumption.consumption(MALL, day_start(date(2025, 5, 1)), now)
    assert rows[1][2] == pytest.approx(expected["consumption_kwh"].iloc[0])
    assert rows[-1][2] == 0  # not read yet
