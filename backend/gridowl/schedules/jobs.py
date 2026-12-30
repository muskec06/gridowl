# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Scheduled work of the schedules module."""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from gridowl.connectors.base import ConnectorError
from gridowl.connectors.models import ConnectorKind
from gridowl.connectors.service import market_accounts, schedule_gateway
from gridowl.jobs.registry import JobContext, JobKind
from gridowl.market import service as market
from gridowl.metering import service as metering
from gridowl.metering.models import SettlementUnit
from gridowl.schedules import instructions

DAY = timedelta(days=1)


def _operator_data(context: JobContext) -> dict[str, int]:
    """Instructions to the units, SMF and direction: today, and the last days again, because they
    are corrected."""
    session, day = context.session, context.day
    back = int(context.parameters.get("days_back", 2))
    days = [day] if context.backfill else [day - n * DAY for n in range(back, -1, -1)]
    query = select(SettlementUnit).where(
        SettlementUnit.organization_id == context.organization_id, SettlementUnit.code.is_not(None)
    )
    units = [(unit.code or "", unit) for unit in session.scalars(query)]
    accounts = market_accounts(session, context.organization_id, ConnectorKind.TPYS)
    if not accounts:
        context.log("no participant has a connection to TPYS")
    new = changed = 0
    unknown: set[str] = set()
    for account in accounts:
        try:
            with schedule_gateway(account, context.settings) as gateway:
                for one in days:
                    found = gateway.instructions(one)
                    # the participant answers for these units on the day, its own or not
                    mine = {
                        code: unit
                        for code, unit in units
                        if metering.acting_party_id(session, unit, one) == account.party_id
                    }
                    unknown |= {row.unit_code for row in found} - mine.keys()
                    for code, unit in mine.items():
                        rows = [row for row in found if row.unit_code == code]
                        added, moved = instructions.store(session, unit, one, rows, context.now)
                        new, changed = new + added, changed + moved
                    session.commit()
                    try:
                        prices = market.store_operator(
                            session, gateway.system_hours(one), context.now
                        )
                        session.commit()
                        new, changed = new + prices.new, changed + prices.changed
                    except IntegrityError:
                        # another organization's run stored the same hours
                        session.rollback()
        except ConnectorError as error:
            context.fail(error.code, f"{account.name}: {error}")
        session.commit()  # what was read before an error stays
    if unknown:
        context.log(f"instructions for unknown units: {', '.join(sorted(unknown))}")
    context.log(f"{days[0]} to {days[-1]}: {new} new, {changed} changed")
    return {"new": new, "changed": changed}


OPERATOR_DATA = JobKind(
    "operator-data", _operator_data, schedule="*:35", parameters={"days_back": 2}
)
