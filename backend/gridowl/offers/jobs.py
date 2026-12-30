# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Scheduled work of the offers module."""

from datetime import timedelta

from gridowl.connectors.base import ConnectorError
from gridowl.connectors.service import market_accounts, offer_gateway
from gridowl.jobs.registry import JobContext, JobKind
from gridowl.offers import results

DAY = timedelta(days=1)


def _results(context: JobContext) -> dict[str, int]:
    """Tomorrow, and the last days again, because results are corrected."""
    session, day = context.session, context.day
    back = int(context.parameters.get("days_back", 2))
    days = [day] if context.backfill else [day + n * DAY for n in range(-back, 2)]
    new = changed = 0
    accounts = market_accounts(session, context.organization_id)
    if not accounts:
        context.log("no participant has a connection to the day-ahead market")
    for account in accounts:
        try:
            with offer_gateway(account, context.settings) as gateway:
                for one in days:
                    added, replaced = results.fetch(session, gateway, account, one, context.now)
                    new, changed = new + added, changed + replaced
        except ConnectorError as error:
            context.fail(error.code, f"{account.name}: {error}")
        session.commit()  # what was read before an error stays
    context.log(f"{days[0]} to {days[-1]}: {new} new, {changed} changed")
    return {"new": new, "changed": changed}


# when exactly the results come out is not confirmed, so the afternoon is asked several times
OFFER_RESULTS = JobKind(
    "offer-results",
    _results,
    schedule="08:25, 13:35, 14:05, 14:35, 15:35, 17:35",
    parameters={"days_back": 2},
)
