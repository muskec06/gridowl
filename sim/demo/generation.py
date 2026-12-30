# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Hourly output of the demo plants: a run-of-river hydro plant and a solar plant, in kWh."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import lru_cache
from typing import Literal

import numpy as np
import pandas as pd

from gridowl.core.time import day_start
from sim.demo import weather
from sim.demo.clock import EPOCH, between, daily_noise, hourly_noise, hours_until, local, rng


@dataclass(frozen=True)
class DemoPlant:
    plant_id: str
    name: str
    kind: Literal["hydro", "solar"]
    capacity_kw: float
    licensed: bool


HYDRO = DemoPlant("80000001", "Demo River Plant", "hydro", 6400, licensed=True)
SOLAR = DemoPlant("80000002", "Demo Solar Plant", "solar", 990, licensed=False)
PLANTS = [HYDRO, SOLAR]


def plant(plant_id: str) -> DemoPlant:
    return next(p for p in PLANTS if p.plant_id == plant_id)


def _outages(p: DemoPlant, days: int, yearly: float) -> np.ndarray:
    """1 = available, 0 = out; an outage starts on a random hour and lasts 3 to 30 hours."""
    available = np.ones(days * 24)
    for i in range(days):
        draw = rng(f"outage-{p.plant_id}", EPOCH + timedelta(days=i))
        if draw.random() < yearly / 365:
            first = i * 24 + int(draw.integers(0, 24))
            available[first : first + int(draw.integers(3, 31))] = 0
    return available


def _hydro(p: DemoPlant, end: date, index: pd.DatetimeIndex) -> np.ndarray:
    day = local(index)[::24].day_of_year.to_numpy()
    # snow melt peaks in April, the river is lowest in September
    season = (
        0.10
        + 0.95 * np.exp(-(((day - 105) / 45) ** 2))
        + 0.22 * np.exp(-((((day - 352) % 365 - 14) / 40) ** 2))
    )
    flow = season * np.exp(0.28 * daily_noise("river", end, memory=0.93))
    flow = np.where(flow < 0.12, 0.0, np.clip(flow, 0, 1))  # below the turbine's minimum: stop
    ripple = 1 + 0.015 * hourly_noise("river", end)
    return p.capacity_kw * np.clip(np.repeat(flow, 24) * ripple, 0, 1)


def _solar(p: DemoPlant, end: date, index: pd.DatetimeIndex) -> np.ndarray:
    air = weather.archive(index[0].to_pydatetime(), day_start(end + timedelta(days=1)))
    radiation = air["shortwave_radiation"].to_numpy()
    cell = air["temperature_2m"].to_numpy() + 0.025 * radiation
    ideal = 1.12 * radiation / 1000 * (1 - 0.004 * (cell - 25))  # tilt gain, heat loss
    return p.capacity_kw * np.clip(ideal * (1 + 0.02 * hourly_noise("solar", end)), 0, 0.98)


@lru_cache(maxsize=8)
def _series(plant_id: str, end: date) -> pd.DataFrame:
    p = plant(plant_id)
    index = hours_until(end)
    is_hydro = p.kind == "hydro"
    output = _hydro(p, end, index) if is_hydro else _solar(p, end, index)
    output = output * _outages(p, len(index) // 24, yearly=9 if is_hydro else 4)
    own_use = p.capacity_kw * 0.004
    return pd.DataFrame(
        {
            "generation_kwh": output.round(3),
            "consumption_kwh": np.where(output > 0, 0.0, round(own_use, 3)),
        },
        index=index,
    )


def generation(plant_id: str, start: datetime, end: datetime) -> pd.DataFrame:
    """Metered supply and own use for start <= hour < end."""
    return between(_series(plant_id, date(max(end.year, EPOCH.year) + 1, 12, 31)), start, end)
