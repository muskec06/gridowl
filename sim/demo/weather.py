# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Hourly demo weather: an archive (what happened) and noisier forecasts of it.

Column names follow Open-Meteo, see docs/integrations/open-meteo.md.
"""

from datetime import date, datetime
from functools import lru_cache

import numpy as np
import pandas as pd

from gridowl.core.time import market_day_period
from sim.demo.clock import EPOCH, between, daily_noise, hourly_noise, hours_until, local, rng

LATITUDE, LONGITUDE = 39.0, 33.0  # middle of the country, no particular site
VARIABLES = [
    "temperature_2m",
    "apparent_temperature",
    "relative_humidity_2m",
    "dew_point_2m",
    "wind_speed_10m",
    "shortwave_radiation",
    "cloud_cover",
    "precipitation",
]
MAX_LEAD_DAYS = 7


def clear_sky(index: pd.DatetimeIndex) -> np.ndarray:
    """Global radiation without clouds in W/m², from the sun's height at mid-hour."""
    middle = index + pd.Timedelta(minutes=30)
    day_of_year = middle.day_of_year.to_numpy()
    solar_hour = middle.hour.to_numpy() + middle.minute.to_numpy() / 60 + LONGITUDE / 15
    declination = np.radians(23.45) * np.sin(2 * np.pi * (284 + day_of_year) / 365)
    latitude = np.radians(LATITUDE)
    height = np.sin(latitude) * np.sin(declination) + np.cos(latitude) * np.cos(
        declination
    ) * np.cos(np.radians(15 * (solar_hour - 12)))
    height = np.clip(height, 0, None)
    return 1098 * height * np.exp(-0.057 / np.clip(height, 0.02, None))


def _derive(
    index: pd.DatetimeIndex,
    temperature: np.ndarray,
    humidity: np.ndarray,
    wind: np.ndarray,
    cloud: np.ndarray,
    rain: np.ndarray,
) -> pd.DataFrame:
    """Complete the variables that follow from the others, with physical limits."""
    humidity = np.clip(humidity, 12, 100)
    cloud = np.clip(cloud, 0, 100)
    wind = np.clip(wind, 0, None)
    a, b = 17.625, 243.04  # Magnus formula
    gamma = np.log(humidity / 100) + a * temperature / (b + temperature)
    dew_point = b * gamma / (a - gamma)
    vapour = humidity / 100 * 6.105 * np.exp(17.27 * temperature / (237.7 + temperature))
    radiation = clear_sky(index) * (1 - 0.75 * (cloud / 100) ** 3)
    values = {
        "temperature_2m": temperature,
        "apparent_temperature": temperature + 0.33 * vapour - 0.7 * wind / 3.6 - 4,
        "relative_humidity_2m": humidity,
        "dew_point_2m": dew_point,
        "wind_speed_10m": wind,
        "shortwave_radiation": radiation,
        "cloud_cover": cloud,
        "precipitation": np.clip(rain, 0, None),
    }
    return pd.DataFrame(values, index=index).round(1)


@lru_cache(maxsize=4)
def _archive(end: date) -> pd.DataFrame:
    index = hours_until(end)
    clock = local(index)
    hour = clock.hour.to_numpy()
    season = np.cos(2 * np.pi * (clock.day_of_year.to_numpy() - 205) / 365.25)  # 1 = late July
    cloud_day = np.repeat(daily_noise("cloud", end, memory=0.6), 24)
    cloud = 45 - 25 * season + 28 * cloud_day + 8 * hourly_noise("cloud", end)
    clear = 1 - np.clip(cloud, 0, 100) / 100
    swing = np.cos(2 * np.pi * (hour - 15) / 24)  # warmest at 15:00
    temperature = (
        12.5
        + 12 * season
        + 3 * np.repeat(daily_noise("temperature", end, memory=0.8), 24)
        + (3 + 4 * clear) * swing
        + 0.3 * hourly_noise("temperature", end)
    )
    humidity = 60 - 12 * season - 14 * swing + 0.15 * (cloud - 45)
    wind = 9 + 4 * np.repeat(daily_noise("wind", end, memory=0.5), 24) + 3 * swing
    rain = np.where(cloud > 85, 0.08 * (cloud - 85) + 0.4 * hourly_noise("rain", end), 0.0)
    return _derive(index, temperature, humidity, wind, cloud, rain)


def archive(start: datetime, end: datetime) -> pd.DataFrame:
    """Actual weather for start <= hour < end (UTC index)."""
    return between(_archive(_cache_end(end)), start, end)


def _cache_end(end: datetime) -> date:
    """End of the next year, so that neighbouring calls share one cached series."""
    return date(max(end.year, EPOCH.year) + 1, 12, 31)


def forecast(issued_at: datetime, start: datetime, end: datetime) -> pd.DataFrame:
    """Forecast issued at a time. The error grows with the lead and shrinks with every new issue."""
    issue_day, _ = market_day_period(issued_at)
    frame = archive(start, end)
    index = pd.DatetimeIndex(frame.index)
    target_days = [stamp.date() for stamp in local(index)]
    errors: dict[date, np.ndarray] = {}
    for day in sorted(set(target_days)):
        lead = min(max((day - issue_day).days, 0), MAX_LEAD_DAYS)
        # sum of the corrections still to come: a later issue keeps the remaining ones
        parts = [rng("forecast", day, step).standard_normal(4) for step in range(lead + 1)]
        errors[day] = np.sum(parts, axis=0)
    error = np.array([errors[day] for day in target_days]).reshape(-1, 4)
    return _derive(
        index,
        frame["temperature_2m"].to_numpy() + 0.6 * error[:, 0],
        frame["relative_humidity_2m"].to_numpy() + 3 * error[:, 1],
        frame["wind_speed_10m"].to_numpy() + 1.2 * error[:, 2],
        frame["cloud_cover"].to_numpy() + 9 * error[:, 3],
        frame["precipitation"].to_numpy(),
    )
