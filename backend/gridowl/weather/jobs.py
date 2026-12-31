# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Scheduled work of the weather module."""

from collections.abc import Callable
from datetime import timedelta

from sqlalchemy import select

from gridowl.connectors.base import ConnectorError, WeatherSource
from gridowl.connectors.service import has_weather, weather_source
from gridowl.jobs.registry import JobContext, JobKind
from gridowl.metering.models import Site
from gridowl.weather import service


def _each_site(context: JobContext, fetch: Callable[[Site, WeatherSource], int]) -> dict[str, int]:
    if not has_weather(context.settings):
        context.log("no weather service is set up")
        return {}
    sites = context.session.scalars(
        select(Site).where(Site.organization_id == context.organization_id).order_by(Site.id)
    ).all()
    counts = {"sites": 0, "hours": 0}
    with weather_source(context.settings) as source:
        for site in sites:
            try:
                hours = fetch(site, source)
            except ConnectorError as error:
                context.session.rollback()
                context.fail(error.code, f"{site.name}: {error}")
                continue
            context.session.commit()
            counts["sites"] += 1
            counts["hours"] += hours
            context.log(f"{site.name}: {hours} hours")
    return counts


def _forecast(context: JobContext) -> dict[str, int]:
    return _each_site(
        context,
        lambda site, source: service.fetch_forecast(context.session, site, source, context.now),
    )


def _archive(context: JobContext) -> dict[str, int]:
    """The last days of every site; the whole history for a site that has none yet."""

    def fetch(site: Site, source: WeatherSource) -> int:
        days = int(context.parameters.get("days_back", 12))
        if context.backfill:
            days = 0
        elif service.first_actual(context.session, site.id) is None:
            days = int(context.parameters.get("history_days", 1100))
        first = context.day - timedelta(days=days)
        return service.fetch_archive(context.session, site, source, first, context.day, context.now)

    return _each_site(context, fetch)


# before the morning's consumption forecast, and three more times
WEATHER_FORECAST = JobKind(
    "weather-forecast", _forecast, schedule="01:10, 07:10, 13:10, 19:10", by_day=False
)
WEATHER_ARCHIVE = JobKind(
    "weather-archive",
    _archive,
    schedule="05:40",
    parameters={"days_back": 12, "history_days": 1100},
)
