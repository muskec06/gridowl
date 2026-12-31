# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Models and forecasts for the demo, as if the jobs had run on the days before.

python -m sim.demo.forecasting adds two organizations for the page checks, with readings straight
from the generators: one has everything a forecast needs, the other has a model but lacks the
readings of the last days, so that a check can walk the whole daily loop.
"""

import os
from datetime import date, datetime, timedelta

import pandas as pd
from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from gridowl.core import records
from gridowl.core.auth import hash_password
from gridowl.core.db import make_engine, make_session_factory
from gridowl.core.models import Organization, OrganizationKind, Role, User
from gridowl.core.time import day_start, market_day_period, utc_now
from gridowl.forecast import backtest
from gridowl.forecast import service as forecast
from gridowl.forecast.models import Backtest
from gridowl.forecast.training import active_model, train_unit
from gridowl.metering import readings
from gridowl.metering import service as metering
from gridowl.metering.models import Meter, Quality, SettlementUnit, Site
from gridowl.settings import Settings, get_settings
from gridowl.weather.models import WeatherActual, WeatherForecast
from sim.demo import consumption, weather
from sim.demo.field import deliver
from sim.demo.seed import connect_epys, seed_master_data
from sim.demo.trading import give, past_prices, trade

DAY = timedelta(days=1)
PAST_ISSUES = 14  # days with a forecast from before the demo was started
HISTORY = 150 * DAY  # of the second organization
LACKING = 3  # days without readings in the organization of the daily loop
ISSUE = timedelta(hours=10, minutes=30)


def _rows(frame: pd.DataFrame, fixed: dict[str, object]) -> list[dict[str, object]]:
    return [
        fixed | {"hour": stamp.to_pydatetime()} | {str(k): value for k, value in row.items()}
        for stamp, row in zip(pd.DatetimeIndex(frame.index), frame.to_dict("records"), strict=True)
    ]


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
            session.execute(insert(w), _rows(frame, {"site_id": site.id, "issued_at": issued}))


def issue_days(session: Session, unit: SettlementUnit, now: datetime, settings: Settings) -> None:
    """The last days as the jobs would have gone: a model that has not seen them forecasts them,
    then a new one is trained and forecasts the days to come."""
    today = market_day_period(now)[0]
    if active_model(session, unit.id) is None:
        train_unit(session, unit, day_start(today - PAST_ISSUES * DAY), settings)
        for n in range(PAST_ISSUES, 0, -1):
            moment = day_start(today - n * DAY) + ISSUE
            forecast.issue(session, unit, moment, forecast.delivery_days(moment), settings)
        session.commit()
        train_unit(session, unit, now, settings)
    forecast.issue(session, unit, now, forecast.delivery_days(now), settings)
    session.commit()


def backtest_once(session: Session, unit: SettlementUnit, now: datetime) -> None:
    query = select(Backtest.id).where(Backtest.settlement_unit_id == unit.id)
    start = metering.first_reading(session, unit)
    if start is None or session.scalar(query.limit(1)) is not None:
        return
    last = market_day_period(now)[0] - 2 * DAY
    first = last - (PAST_ISSUES - 1) * DAY
    source = backtest.database_source(session, unit)
    result = backtest.run(source, market_day_period(start)[0], first, last, now)
    backtest.store(session, unit, first, last, 1, now, backtest.summarize(result))


def prepare(session: Session, admin: User, now: datetime, settings: Settings) -> None:
    """Weather forecasts of the last days, a model, its forecasts and a backtest."""
    past_weather(session, records.list_own(session, Site, admin), market_day_period(now)[0])
    session.commit()
    for unit in forecast.units(session, admin.organization_id):
        issue_days(session, unit, now, settings)
        backtest_once(session, unit, now)
        model = active_model(session, unit.id)
        if model:
            print(f"demo forecast: model error {model.metrics['mape']} % on its test days")


def _history(session: Session, admin: User, now: datetime, readings_until: datetime) -> None:
    today = market_day_period(now)[0]
    start = day_start(today) - HISTORY
    for meter in records.list_own(session, Meter, admin):
        if meter.external_id not in {demo.meter_id for demo in consumption.METERS}:
            continue
        frame = consumption.consumption(meter.external_id, start, readings_until)
        values = [
            readings.HourValue(stamp.to_pydatetime(), kwh / 1000, 0.0, Quality.MEASURED)
            for stamp, kwh in zip(
                pd.DatetimeIndex(frame.index), frame["consumption_kwh"], strict=True
            )
        ]
        readings.store(session, meter, values, "excel")
    for site in records.list_own(session, Site, admin):
        air = weather.archive(start, day_start(today - 2 * DAY))
        session.execute(insert(WeatherActual), _rows(air, {"site_id": site.id, "received_at": now}))
        fresh = weather.forecast(now, day_start(today - 2 * DAY), day_start(today + 7 * DAY))
        session.execute(
            insert(WeatherForecast), _rows(fresh, {"site_id": site.id, "issued_at": now})
        )
    session.commit()


def _organization(session: Session, name: str, login: str, settings: Settings) -> User:
    owner = Organization(name=name, kind=OrganizationKind.SUPPLIER)
    session.add(owner)
    session.flush()
    admin = User(
        organization_id=owner.id,
        email=f"{login}@example.com",
        name=login,
        password_hash=hash_password(os.environ["GRIDOWL_ADMIN_PASSWORD"]),
        role=Role.ADMIN,
    )
    session.add(admin)
    session.commit()
    seed_master_data(session, admin, settings)
    return admin


def main() -> None:
    settings, now = get_settings(), utc_now()
    with make_session_factory(make_engine(settings.database_url))() as session:
        admin = _organization(session, "Demo Forecast", "forecast", settings)
        hour = now.replace(minute=0, second=0, microsecond=0)
        _history(session, admin, now, hour - consumption.USUAL_DELAY)
        account = connect_epys(session, admin, settings)
        past_prices(session, market_day_period(now)[0], now)
        trade(session, account, market_day_period(now)[0], now)
        prepare(session, admin, now, settings)
        for unit in forecast.units(session, admin.organization_id):
            give(session, unit, admin, market_day_period(now)[0], PAST_ISSUES)
        deliver(session, admin, now)

        admin = _organization(session, "Demo Loop", "loop", settings)
        lacking = day_start(market_day_period(now)[0] - LACKING * DAY)
        _history(session, admin, now, lacking)
        for unit in forecast.units(session, admin.organization_id):
            train_unit(session, unit, lacking, settings)
        session.commit()


if __name__ == "__main__":
    main()
