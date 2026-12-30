# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn, SimClock
from gridowl.connectors.service import weather_source
from gridowl.core.models import Organization, Role
from gridowl.core.time import day_start, market_day_period
from gridowl.job_kinds import JOB_KINDS
from gridowl.jobs.registry import JobContext
from gridowl.metering.models import Site
from gridowl.settings import Settings
from gridowl.weather import service
from gridowl.weather.models import WeatherActual, WeatherForecast

DAY = timedelta(days=1)


@pytest.fixture
def site(session: Session, organization: Organization) -> Site:
    row = Site(organization_id=organization.id, name="Place", latitude=39.0, longitude=33.0)
    session.add(row)
    session.commit()
    return row


def _run(kind: str, session: Session, site: Site, settings: Settings, now: datetime) -> JobContext:
    context = JobContext(
        session=session,
        settings=settings,
        organization_id=site.organization_id,
        day=market_day_period(now)[0],
        now=now,
        backfill=False,
        parameters={"days_back": 12, "history_days": 30},
    )
    JOB_KINDS[kind].function(context)
    return context


def _temperatures(hours: list[service.WeatherHour]) -> list[float | None]:
    return [hour.values["temperature_2m"] for hour in hours]


def test_every_forecast_is_kept_and_the_past_knows_only_its_own(
    session: Session, site: Site, settings: Settings, sim_http: TestClient, sim_clock: SimClock
) -> None:
    first_issue = sim_clock.now
    start, end = day_start(date(2026, 4, 12)), day_start(date(2026, 4, 13))
    _run("weather-forecast", session, site, settings, sim_clock.now)
    before = service.known_at(session, site.id, start, end, first_issue)
    assert len(before) == 24
    assert service.known_at(session, site.id, start, end, first_issue - DAY) == []

    sim_clock.now += DAY
    _run("weather-forecast", session, site, settings, sim_clock.now)
    newer = service.known_at(session, site.id, start, end, sim_clock.now)
    assert _temperatures(newer) != _temperatures(before)
    assert service.known_at(session, site.id, start, end, first_issue) == before


def test_a_forecast_never_changes_the_archive(
    session: Session, site: Site, settings: Settings, sim_http: TestClient, sim_clock: SimClock
) -> None:
    _run("weather-archive", session, site, settings, sim_clock.now)
    start, end = day_start(date(2026, 4, 1)), day_start(date(2026, 4, 12))
    happened = service.actual(session, site.id, start, end)
    assert happened
    assert happened[-1].start == sim_clock.now - 5 * DAY - timedelta(hours=1)
    _run("weather-forecast", session, site, settings, sim_clock.now)
    assert service.actual(session, site.id, start, end) == happened

    # known now: what happened as far as it is published, then the forecast
    known = service.known_at(session, site.id, start, end, sim_clock.now)
    assert known[: len(happened)] == happened
    assert len(known) > len(happened)
    # a week earlier the last of these days were not published
    earlier = service.known_at(session, site.id, start, end, sim_clock.now - 4 * DAY)
    assert earlier == [h for h in happened if h.start < sim_clock.now - 9 * DAY]


def test_archive_history_once_then_the_last_days(
    session: Session, site: Site, settings: Settings, sim_http: TestClient, sim_clock: SimClock
) -> None:
    def first() -> datetime | None:
        return session.scalar(select(func.min(WeatherActual.hour)))

    _run("weather-archive", session, site, settings, sim_clock.now)
    assert first() == day_start(sim_clock.now.date() - 30 * DAY)
    count = session.scalar(select(func.count()).select_from(WeatherActual)) or 0
    sim_clock.now += DAY
    _run("weather-archive", session, site, settings, sim_clock.now)
    assert session.scalar(select(func.count()).select_from(WeatherActual)) == count + 24


def test_the_archive_shortly_after_midnight(
    session: Session, site: Site, settings: Settings, sim_clock: SimClock, sim_http: TestClient
) -> None:
    """Our day has begun, the day of the service has not."""
    sim_clock.now = day_start(date(2026, 4, 11)) + timedelta(minutes=5)
    context = _run("weather-archive", session, site, settings, sim_clock.now)
    assert (context.day, context.error) == (date(2026, 4, 11), None)


def test_one_bad_site_does_not_stop_the_others(
    session: Session, site: Site, settings: Settings, sim_http: TestClient, sim_clock: SimClock
) -> None:
    session.add(
        Site(organization_id=site.organization_id, name="Nowhere", latitude=99, longitude=0)
    )
    session.commit()
    context = _run("weather-forecast", session, site, settings, sim_clock.now)
    assert context.error == "connector_refused"
    assert session.scalar(select(func.count()).select_from(WeatherForecast)) == 8 * 24


def test_status_api(
    client: TestClient,
    session: Session,
    sign_in: SignIn,
    site: Site,
    settings: Settings,
    sim_http: TestClient,
    sim_clock: SimClock,
) -> None:
    sign_in(Role.VIEWER)
    empty = {"site_id": site.id, "forecast_at": None, "actual_until": None}
    assert client.get("/api/weather/status").json() == [empty]
    with weather_source(settings) as source:
        service.fetch_forecast(session, site, source, sim_clock.now)
    session.commit()
    [row] = client.get("/api/weather/status").json()
    assert (row["forecast_at"], row["actual_until"]) == ("2026-04-10T06:00:00Z", None)
