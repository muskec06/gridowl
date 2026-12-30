# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Client of the Open-Meteo weather service (docs/integrations/open-meteo.md)."""

import time
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx2

from gridowl.connectors import base
from gridowl.connectors.base import WEATHER_VARIABLES, ConnectorError, WeatherHour
from gridowl.connectors.http import Sleep, send
from gridowl.core.time import day_start

_CHUNK = timedelta(days=365)


class OpenMeteoClient:
    """`WeatherSource`. Asks in UTC, so that no local time has to be interpreted."""

    def __init__(
        self,
        forecast_url: str,
        archive_url: str,
        http: httpx2.Client,
        sleep: Sleep = time.sleep,
    ) -> None:
        self._forecast_url = forecast_url
        self._archive_url = archive_url
        self._http = http
        self._sleep = sleep

    def _hours(self, url: str, **parameters: Any) -> list[WeatherHour]:
        parameters |= {"hourly": ",".join(WEATHER_VARIABLES), "timezone": "GMT"}
        response = send(self._http, "GET", url, self._sleep, params=parameters)
        if response.status_code != 200:
            raise ConnectorError(base.REFUSED, f"weather: status {response.status_code}")
        try:
            hourly = response.json()["hourly"]
            columns = [hourly[name] for name in WEATHER_VARIABLES]
            rows = zip(hourly["time"], *columns, strict=True)
            hours = [
                WeatherHour(
                    datetime.fromisoformat(stamp).replace(tzinfo=UTC),
                    {
                        name: None if value is None else float(value)
                        for name, value in zip(WEATHER_VARIABLES, values, strict=True)
                    },
                )
                for stamp, *values in rows
            ]
        except (ValueError, KeyError, TypeError):
            raise ConnectorError(base.BAD_ANSWER, "weather: unexpected answer") from None
        return [hour for hour in hours if hour.values["temperature_2m"] is not None]

    def forecast(self, latitude: float, longitude: float, days: int) -> list[WeatherHour]:
        return self._hours(
            self._forecast_url, latitude=latitude, longitude=longitude, forecast_days=days
        )

    def archive(
        self, latitude: float, longitude: float, first: date, last: date
    ) -> list[WeatherHour]:
        start, end = day_start(first), day_start(last + timedelta(days=1))
        found: list[WeatherHour] = []
        begin, final = start.date(), (end - timedelta(hours=1)).date()
        while begin <= final:
            until = min(begin + _CHUNK, final)
            found += self._hours(
                self._archive_url,
                latitude=latitude,
                longitude=longitude,
                start_date=begin.isoformat(),
                end_date=until.isoformat(),
            )
            begin = until + timedelta(days=1)
        return [hour for hour in found if start <= hour.start < end]
