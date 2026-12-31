# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Scheduled work of the market module."""

from collections.abc import Callable
from datetime import date, datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from gridowl.connectors.base import ConnectorError, MarketData
from gridowl.connectors.service import has_market_data, market_data
from gridowl.jobs.registry import JobContext, JobKind
from gridowl.market import service
from gridowl.market.models import Series
from gridowl.market.service import Stored

Fetch = Callable[[Session, MarketData, date, date, datetime], Stored]


def _fetch(context: JobContext, series: Series, fetch: Fetch, days_ahead: int) -> dict[str, int]:
    """The last days again, because published values are corrected; much more the first time."""
    if not has_market_data(context.settings):
        context.log("no price service is set up")
        return {}
    days = int(context.parameters.get("days_back", 7))
    if context.backfill:
        days, days_ahead = 0, 0
    elif service.is_empty(context.session, series):
        days = int(context.parameters.get("history_days", 400))
    first = context.day - timedelta(days=days)
    last = context.day + timedelta(days=days_ahead)
    stored = Stored()
    try:
        with market_data(context.settings) as source:
            for attempt in (1, 2):
                try:
                    stored = fetch(context.session, source, first, last, context.now)
                    context.session.commit()
                    break
                except IntegrityError:
                    # another organization's run stored the same hours at the same moment
                    context.session.rollback()
                    if attempt == 2:
                        raise
    except ConnectorError as error:
        context.session.rollback()
        context.fail(error.code, str(error))
    context.log(f"{first} to {last}: {stored.new} new, {stored.changed} changed")
    return {"new": stored.new, "changed": stored.changed}


def _day_ahead(context: JobContext) -> dict[str, int]:
    return _fetch(context, Series.PTF, service.fetch_day_ahead, days_ahead=1)


def _balancing(context: JobContext) -> dict[str, int]:
    return _fetch(context, Series.SMF, service.fetch_balancing, days_ahead=0)


_PARAMETERS = {"days_back": 7, "history_days": 400}
# when exactly the prices come out is not confirmed, so the afternoon is asked several times
MARKET_DAY_AHEAD = JobKind(
    "market-day-ahead",
    _day_ahead,
    schedule="08:20, 13:20, 13:50, 14:20, 15:20, 17:20",
    parameters=_PARAMETERS,
)
MARKET_BALANCING = JobKind("market-balancing", _balancing, schedule="*:25", parameters=_PARAMETERS)
