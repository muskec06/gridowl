# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Open-Meteo's forecast and archive services over the demo weather.

Every place has the weather of the demo site. As in the real service, a newer forecast is closer
to what happens, hours the archive does not have yet are null, and errors carry a reason.
"""

from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Any

import pandas as pd
from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse

from gridowl.core.time import utc_now
from sim.demo import weather

ARCHIVE_DELAY = timedelta(days=5)
Number = Annotated[float, Query()]


def _midnight(day: date) -> datetime:
    return datetime.combine(day, time(), UTC)


def _refuse(reason: str) -> JSONResponse:
    return JSONResponse({"error": True, "reason": reason}, status_code=400)


def _answer(frame: pd.DataFrame, names: list[str]) -> dict[str, Any]:
    columns = {
        name: [None if pd.isna(value) else float(value) for value in frame[name]] for name in names
    }
    stamps = [stamp.strftime("%Y-%m-%dT%H:%M") for stamp in pd.DatetimeIndex(frame.index)]
    return {"utc_offset_seconds": 0, "timezone": "GMT", "hourly": {"time": stamps, **columns}}


def create_weather(clock: Callable[[], datetime] = utc_now) -> FastAPI:
    app = FastAPI()

    def check(latitude: float, longitude: float, names: list[str]) -> str | None:
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            return "Latitude and longitude must be in range"
        unknown = [name for name in names if name not in weather.VARIABLES]
        return f"Unknown variable {unknown[0]}" if unknown else None

    @app.get("/v1/forecast", response_model=None)
    def forecast(  # pyright: ignore[reportUnusedFunction]
        latitude: Number, longitude: Number, hourly: str, forecast_days: int = 7
    ) -> dict[str, Any] | JSONResponse:
        names = hourly.split(",")
        if problem := check(latitude, longitude, names):
            return _refuse(problem)
        if not 0 < forecast_days <= 16:
            return _refuse("Forecast days is invalid")
        start = _midnight(clock().date())
        frame = weather.forecast(clock(), start, start + timedelta(days=forecast_days))
        return _answer(frame, names)

    @app.get("/v1/archive", response_model=None)
    def archive(  # pyright: ignore[reportUnusedFunction]
        latitude: Number, longitude: Number, hourly: str, start_date: date, end_date: date
    ) -> dict[str, Any] | JSONResponse:
        names = hourly.split(",")
        if problem := check(latitude, longitude, names):
            return _refuse(problem)
        if end_date < start_date or end_date > clock().date():
            return _refuse("Parameter 'end_date' is out of allowed range")
        frame = weather.archive(_midnight(start_date), _midnight(end_date + timedelta(days=1)))
        published = frame.loc[frame.index < pd.Timestamp(clock() - ARCHIVE_DELAY)]
        return _answer(published.reindex(frame.index), names)

    return app
