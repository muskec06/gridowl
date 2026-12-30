# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Scheduled work of the metering module."""

from datetime import timedelta

from sqlalchemy import select

from gridowl.connectors.base import ConnectorError
from gridowl.core.errors import Problem
from gridowl.jobs.registry import JobContext, JobKind
from gridowl.metering import gaps, service
from gridowl.metering.models import Meter


def _meter_sync(context: JobContext) -> dict[str, int]:
    """Fetch the last days of every meter with a portal connection."""
    days_back = 0 if context.backfill else int(context.parameters.get("days_back", 3))
    first = context.day - timedelta(days=days_back)
    meters = context.session.scalars(
        select(Meter)
        .where(Meter.organization_id == context.organization_id, Meter.active)
        .where(Meter.connector_account_id.is_not(None))
        .order_by(Meter.id)
    ).all()
    counts = {"meters": 0, "new": 0, "changed": 0}
    for meter in meters:
        try:
            result = service.sync_meter(
                context.session, meter, first, context.day, context.settings, context.user
            )
        except (ConnectorError, Problem) as error:
            context.fail(error.code, f"{meter.name}: {error}")
            continue
        counts["meters"] += 1
        counts["new"] += result.new
        counts["changed"] += result.changed
        context.log(f"{meter.name}: {result.new} new, {result.changed} changed")
    return counts


def _fill_gaps(context: JobContext) -> dict[str, int]:
    """Stand-in values for the late hours of every active meter."""
    days_back = 0 if context.backfill else int(context.parameters.get("days_back", 8))
    first = context.day - timedelta(days=days_back)
    meters = context.session.scalars(
        select(Meter)
        .where(Meter.organization_id == context.organization_id, Meter.active)
        .order_by(Meter.id)
    ).all()
    counts = {"filled": 0, "missing": 0}
    for meter in meters:
        found = gaps.fill_gaps(context.session, meter, first, context.day, context.now)
        context.session.commit()
        counts["filled"] += found.filled
        counts["missing"] += found.missing
        if found.filled or found.missing:
            context.log(f"{meter.name}: {found.filled} filled, {found.missing} missing")
    return counts


METER_SYNC = JobKind("meter-sync", _meter_sync, schedule="*:20", parameters={"days_back": 3})
# a few minutes after the sync; a reading that arrives later still replaces its fill
FILL_GAPS = JobKind("fill-gaps", _fill_gaps, schedule="*:25", parameters={"days_back": 8})
