# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Scheduled work of the settlement module."""

from datetime import timedelta

from gridowl.connectors.base import ConnectorError
from gridowl.connectors.models import ConnectorKind
from gridowl.connectors.service import market_accounts, settlement_source
from gridowl.core.time import next_month
from gridowl.jobs.registry import JobContext, JobKind
from gridowl.settlement import payments, service


def _settlement_data(context: JobContext) -> dict[str, int]:
    """New publications of the last months, because corrections come up to a year later; on
    request only the month of the day."""
    session = context.session
    back = 0 if context.backfill else int(context.parameters.get("months_back", 13))
    months = [context.day.replace(day=1)]
    while len(months) <= back:
        months.append((months[-1] - timedelta(days=1)).replace(day=1))
    accounts = market_accounts(session, context.organization_id, ConnectorKind.EPYS)
    if not accounts:
        context.log("no participant has a connection to EPYS")
    versions = hours = 0
    for account in accounts:
        try:
            with settlement_source(account, context.settings) as source:
                for month in reversed(months):
                    new, read = service.fetch(session, account, source, month, context.now)
                    session.commit()  # what was read before an error stays
                    if new:
                        context.log(f"{account.name}: {month:%Y-%m}, {new} new versions")
                    versions, hours = versions + new, hours + read
        except ConnectorError as error:
            session.rollback()  # half a version is none
            account.last_error, account.last_error_at = error.code, context.now
            context.fail(error.code, f"{account.name}: {error}")
        session.commit()
    return {"versions": versions, "hours": hours}


SETTLEMENT_DATA = JobKind(
    "settlement-data", _settlement_data, schedule="06:20", parameters={"months_back": 13}
)


def _payments(context: JobContext) -> dict[str, int]:
    """Invoices of the last weeks, on request those of the day's month; collateral as it is now."""
    session, day = context.session, context.day
    first = day - timedelta(days=int(context.parameters.get("days_back", 60)))
    last = day
    if context.backfill:
        first = day.replace(day=1)
        last = next_month(day) - timedelta(days=1)
    accounts = market_accounts(session, context.organization_id, ConnectorKind.EPYS)
    if not accounts:
        context.log("no participant has a connection to EPYS")
    invoices = changed = 0
    for account in accounts:
        try:
            with settlement_source(account, context.settings) as source:
                new, other = payments.fetch_invoices(session, account, source, first, last)
                invoices, changed = invoices + new, changed + other
                if payments.fetch_collateral(session, account, source, context.now):
                    context.log(f"{account.name}: collateral changed")
        except ConnectorError as error:
            account.last_error, account.last_error_at = error.code, context.now
            context.fail(error.code, f"{account.name}: {error}")
        session.commit()
    return {"invoices": invoices, "changed": changed}


PAYMENTS = JobKind("payments", _payments, schedule="*:40", parameters={"days_back": 60})
