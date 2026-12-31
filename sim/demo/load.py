# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Fill the demo with readings: python -m sim.demo.load <folder of workbooks>.

Imports the workbooks and fetches the same months from the simulated portals, which must be
running. Can be repeated; only newer readings are stored.
"""

import sys
from datetime import timedelta
from pathlib import Path

from sqlalchemy import select

from gridowl.connectors.service import market_data, settlement_source, weather_source
from gridowl.core import records
from gridowl.core.db import make_engine, make_session_factory
from gridowl.core.models import Role, User
from gridowl.core.time import market_today, utc_now
from gridowl.market import service as market
from gridowl.metering.gaps import fill_gaps
from gridowl.metering.imports import import_workbooks
from gridowl.metering.models import Meter, Site
from gridowl.metering.service import sync_meter
from gridowl.settings import get_settings
from gridowl.settlement import payments
from gridowl.settlement import service as settlement
from gridowl.weather.service import fetch_archive, fetch_forecast
from sim.demo.field import deliver
from sim.demo.forecasting import prepare
from sim.demo.seed import connect_epys
from sim.demo.trading import trade


def main(folder: Path) -> None:
    settings, now, today = get_settings(), utc_now(), market_today()
    files = [(path.name, path.read_bytes()) for path in sorted(folder.glob("*.xlsx"))]
    with make_session_factory(make_engine(settings.database_url))() as session:
        admin = session.scalars(select(User).where(User.role == Role.ADMIN).limit(1)).one()
        reports = import_workbooks(session, files, admin, now, confirm=True)
        months = [r.first for r in reports if r.first]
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
        with market_data(settings) as prices:
            year_ago = today - timedelta(days=400)
            stored = market.fetch_day_ahead(
                session, prices, year_ago, today + timedelta(days=1), now
            ) + market.fetch_balancing(session, prices, year_ago, today, now)
        account = connect_epys(session, admin, settings)
        settled = 0
        with settlement_source(account, settings) as source:
            month = today.replace(day=1)
            for _ in range(4):
                settled += settlement.fetch(session, account, source, month, now)[0]
                month = (month - timedelta(days=1)).replace(day=1)
            payments.fetch_invoices(session, account, source, today - timedelta(days=90), today)
            payments.fetch_collateral(session, account, source, now)
        traded = trade(session, account, today, now)
        session.commit()
        prepare(session, admin, now, settings)
        deliver(session, admin, now)
    print(f"demo readings: {sum(r.new for r in reports)} hours imported, {fetched} fetched")
    print(f"demo weather: {hours} hours")
    print(f"demo prices: {stored.new} values")
    print(f"demo settlements: {settled} versions")
    print(f"demo matching results: {traded} hours")
    print(f"demo gaps: {filled} hours filled until their readings arrive")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
