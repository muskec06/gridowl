# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Fill the demo with readings: python -m sim.demo.load <folder of workbooks>.

Imports the workbooks and fetches the same months from the simulated portals, which must be
running. Can be repeated; only newer readings are stored.
"""

import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from gridowl.connectors.service import weather_source
from gridowl.core import records
from gridowl.core.db import make_engine, make_session_factory
from gridowl.core.models import Role, User
from gridowl.core.time import day_start, market_day_period, market_today, utc_now
from gridowl.forecast import service as forecast
from gridowl.forecast.models import ForecastRun
from gridowl.forecast.training import active_model, train_unit
from gridowl.metering.gaps import fill_gaps
from gridowl.metering.imports import import_workbooks
from gridowl.metering.models import Meter, SettlementUnit, Site
from gridowl.metering.service import sync_meter
from gridowl.settings import Settings, get_settings
from gridowl.weather.models import WeatherForecast
from gridowl.weather.service import fetch_archive, fetch_forecast
from sim.demo import weather

DAY = timedelta(days=1)
PAST_ISSUES = 14  # days with a forecast from before the demo was started
ISSUE = timedelta(hours=10, minutes=30)


def past_weather(session: Session, sites: list[Site], today: date) -> None:
    """The weather forecasts that the job would have stored on the last days."""
    w = WeatherForecast
    for site in sites:
        for n in range(PAST_ISSUES + 1, 0, -1):
            issued = day_start(today - timedelta(days=n)) + timedelta(hours=7, minutes=10)
            query = select(w.hour).where(w.site_id == site.id, w.issued_at == issued)
            if session.scalar(query.limit(1)) is not None:
                continue
            frame = weather.forecast(
                issued, day_start(market_day_period(issued)[0]), issued + 5 * DAY
            )
            stamps = pd.DatetimeIndex(frame.index)
            session.execute(
                insert(w),
                [
                    {"site_id": site.id, "issued_at": issued, "hour": stamp.to_pydatetime()}
                    | {str(name): value for name, value in row.items()}
                    for stamp, row in zip(stamps, frame.to_dict("records"), strict=True)
                ],
            )


def issue_days(session: Session, unit: SettlementUnit, now: datetime, settings: Settings) -> None:
    """The forecasts of the last days as the job would have made them, and today's."""
    issued = session.scalars(
        select(ForecastRun.issued_at).where(ForecastRun.settlement_unit_id == unit.id)
    ).all()
    today = market_day_period(now)[0]
    for n in range(PAST_ISSUES, 0, -1):
        moment = day_start(today - timedelta(days=n)) + ISSUE
        if not issued:
            forecast.issue(session, unit, moment, forecast.delivery_days(moment), settings)
    forecast.issue(session, unit, now, forecast.delivery_days(now), settings)
    session.commit()


def main(folder: Path) -> None:
    settings, now, today = get_settings(), utc_now(), market_today()
    files = [(path.name, path.read_bytes()) for path in sorted(folder.glob("*.xlsx"))]
    with make_session_factory(make_engine(settings.database_url))() as session:
        admin = session.scalars(select(User).where(User.role == Role.ADMIN).limit(1)).one()
        reports = import_workbooks(session, files, admin, now, confirm=True)
        months = [date(r.year, r.month, 1) for r in reports if r.year and r.month]
        first = min(months, default=today - timedelta(days=60))
        fetched = 0
        filled = 0
        hours = 0
        for meter in records.list_own(session, Meter, admin):
            if meter.connector_account_id:
                fetched += sync_meter(session, meter, first, today, settings, admin).new
            filled += fill_gaps(session, meter, first, today, now).filled
        with weather_source(settings) as source:
            for site in records.list_own(session, Site, admin):
                hours += fetch_archive(session, site, source, first, today, now)
                hours += fetch_forecast(session, site, source, now)
        past_weather(session, records.list_own(session, Site, admin), today)
        session.commit()
        for unit in forecast.units(session, admin.organization_id):
            model = active_model(session, unit.id) or train_unit(session, unit, now, settings)
            issue_days(session, unit, now, settings)
            print(f"demo forecast: model error {model.metrics['mape']} % on its test days")
    print(f"demo readings: {sum(r.new for r in reports)} hours imported, {fetched} fetched")
    print(f"demo weather: {hours} hours")
    print(f"demo gaps: {filled} hours filled until their readings arrive")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
