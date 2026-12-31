# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Fetching and reading weather. Other modules use weather only through this file."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import and_, delete, func, insert, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from gridowl.connectors.base import WEATHER_VARIABLES, WeatherHour, WeatherSource
from gridowl.metering.models import Site
from gridowl.weather.models import WeatherActual, WeatherForecast

FORECAST_DAYS = 8
# the archive publishes a day this late; before that, only a forecast can have been known
ARCHIVE_DELAY = timedelta(days=5)


def fetch_forecast(session: Session, site: Site, source: WeatherSource, now: datetime) -> int:
    """Store the newest forecast as a new issue; earlier issues stay."""
    hours = source.forecast(site.latitude, site.longitude, FORECAST_DAYS)
    known = select(WeatherForecast.hour).where(
        WeatherForecast.site_id == site.id, WeatherForecast.issued_at == now
    )
    if hours and session.scalar(known.limit(1)) is None:
        rows = [{"site_id": site.id, "issued_at": now, "hour": h.start, **h.values} for h in hours]
        session.execute(insert(WeatherForecast), rows)
    return len(hours)


def fetch_archive(
    session: Session, site: Site, source: WeatherSource, first: date, last: date, now: datetime
) -> int:
    """Store what happened on the market days first..last, as far as it is published. The service
    counts days in UTC and refuses one that has not begun, which happens after our midnight."""
    last = min(last, now.astimezone(UTC).date())
    if last < first:
        return 0
    hours = source.archive(site.latitude, site.longitude, first, last)
    if hours:
        w = WeatherActual
        session.execute(
            delete(w).where(
                w.site_id == site.id, w.hour >= hours[0].start, w.hour <= hours[-1].start
            ),
            execution_options={"synchronize_session": False},
        )
        rows = [
            {"site_id": site.id, "hour": h.start, "received_at": now, **h.values} for h in hours
        ]
        session.execute(insert(w), rows)
    return len(hours)


def _hour(row: WeatherActual | WeatherForecast) -> WeatherHour:
    return WeatherHour(row.hour, {name: getattr(row, name) for name in WEATHER_VARIABLES})


def actual(session: Session, site_id: int, start: datetime, end: datetime) -> list[WeatherHour]:
    """What happened for start <= hour < end; hours not published yet are left out."""
    w = WeatherActual
    rows = session.scalars(
        select(w).where(w.site_id == site_id, w.hour >= start, w.hour < end).order_by(w.hour)
    )
    return [_hour(row) for row in rows]


def known_at(
    session: Session, site_id: int, start: datetime, end: datetime, moment: datetime
) -> list[WeatherHour]:
    """The best knowledge of start <= hour < end at a moment: the archive where it was published
    by then, otherwise the newest forecast issued by then. Unknown hours are left out."""
    f = WeatherForecast
    newest = (
        select(f.hour, func.max(f.issued_at).label("issued_at"))
        .where(f.site_id == site_id, f.hour >= start, f.hour < end, f.issued_at <= moment)
        .group_by(f.hour)
        .subquery()
    )
    rows = session.scalars(
        select(f)
        .join(newest, and_(f.hour == newest.c.hour, f.issued_at == newest.c.issued_at))
        .where(f.site_id == site_id)
    )
    hours = {row.hour: _hour(row) for row in rows}
    published = min(end, moment - ARCHIVE_DELAY)
    hours |= {hour.start: hour for hour in actual(session, site_id, start, published)}
    return [hours[key] for key in sorted(hours)]


@dataclass(frozen=True)
class SiteWeather:
    site_id: int
    forecast_at: datetime | None  # when the newest forecast was fetched
    actual_until: datetime | None  # newest hour of the archive


def status(session: Session, sites: Sequence[Site]) -> list[SiteWeather]:
    ids = [site.id for site in sites]

    def newest(
        model: type[WeatherActual | WeatherForecast], column: InstrumentedAttribute[datetime]
    ) -> dict[int, datetime]:
        rows = session.execute(
            select(model.site_id, func.max(column))
            .where(model.site_id.in_(ids))
            .group_by(model.site_id)
        )
        return {row[0]: row[1] for row in rows}

    issued = newest(WeatherForecast, WeatherForecast.issued_at)
    until = newest(WeatherActual, WeatherActual.hour)
    return [SiteWeather(i, issued.get(i), until.get(i)) for i in ids]


def first_actual(session: Session, site_id: int) -> datetime | None:
    w = WeatherActual
    return session.scalar(select(func.min(w.hour)).where(w.site_id == site_id))


def newest_issue(session: Session) -> datetime | None:
    """When the newest forecast of any site was issued."""
    return session.scalar(select(func.max(WeatherForecast.issued_at)))
