# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Contract of `WeatherSource`, and what is special about Open-Meteo."""

from datetime import UTC, date, datetime, timedelta

import httpx2
import pytest
from fastapi.testclient import TestClient

from gridowl.connectors.base import WEATHER_VARIABLES, ConnectorError, WeatherSource
from gridowl.connectors.openmeteo import OpenMeteoClient
from gridowl.core.time import day_start

HOUR = timedelta(hours=1)
SIM = ("http://sim/weather/v1/forecast", "http://sim/weather/v1/archive")


@pytest.fixture
def source(sim_http: TestClient) -> WeatherSource:
    return OpenMeteoClient(*SIM, sim_http)


def test_forecast_covers_the_days_to_come(source: WeatherSource) -> None:
    hours = source.forecast(39, 33, 3)  # the simulators' clock: 2026-04-10 06:00 UTC
    assert [h.start for h in hours] == [
        datetime(2026, 4, 10, tzinfo=UTC) + n * HOUR for n in range(72)
    ]
    assert set(hours[0].values) == set(WEATHER_VARIABLES)


def test_archive_gives_market_days_that_are_published(source: WeatherSource) -> None:
    hours = source.archive(39, 33, date(2025, 3, 1), date(2026, 4, 9))
    first = day_start(date(2025, 3, 1))
    assert [h.start for h in hours] == [first + n * HOUR for n in range(len(hours))]
    assert hours[-1].start == datetime(2026, 4, 5, 5, tzinfo=UTC)  # five days behind


def test_a_wrong_place_is_refused(source: WeatherSource) -> None:
    with pytest.raises(ConnectorError) as caught:
        source.forecast(120, 33, 3)
    assert caught.value.code == "connector_refused"


@pytest.mark.parametrize("body", [{}, {"hourly": {"time": ["2026-04-10T00:00"]}}, []])
def test_an_unexpected_answer_is_reported(body: object) -> None:
    transport = httpx2.MockTransport(lambda _: httpx2.Response(200, json=body))
    with pytest.raises(ConnectorError) as caught:
        OpenMeteoClient(*SIM, httpx2.Client(transport=transport)).forecast(39, 33, 1)
    assert caught.value.code == "connector_answer"
