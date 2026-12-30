# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Scheduled work of the forecast module."""

from sqlalchemy import select

from gridowl.core.errors import Problem
from gridowl.core.time import market_day_period
from gridowl.forecast import training
from gridowl.jobs.registry import JobContext, JobKind
from gridowl.metering.models import Direction, SettlementUnit


def _train(context: JobContext) -> dict[str, int]:
    """New models once a month; started by hand, always."""
    session = context.session
    units = session.scalars(
        select(SettlementUnit)
        .where(
            SettlementUnit.organization_id == context.organization_id,
            SettlementUnit.direction == Direction.CONSUMPTION,
        )
        .order_by(SettlementUnit.id)
    ).all()
    counts = {"trained": 0, "activated": 0}
    month = market_day_period(context.now)[0].replace(day=1)
    for unit in units:
        newest = training.newest_model(session, unit.id)
        this_month = newest and market_day_period(newest.trained_at)[0] >= month
        if context.user is None and this_month:
            context.log(f"{unit.name}: trained this month already")
            continue
        try:
            model = training.train_unit(session, unit, context.now, context.settings, context.user)
        except Problem as problem:
            session.rollback()
            if problem.code == "no_history" and context.user is None:
                context.log(f"{unit.name}: no readings yet")
            else:
                context.fail(problem.code, f"{unit.name}: {problem}")
            continue
        counts["trained"] += 1
        counts["activated"] += model.active
        m = model.metrics
        context.log(
            f"{unit.name}: version {model.version}, {model.first_day} to {model.last_day}, "
            f"error {m['mape']} %, two days earlier {m['naive_mape']} %, "
            + ("active" if model.active else "not better, not activated")
        )
    return counts


# looks every night, trains in the first night of a month or when there is no model yet
FORECAST_TRAIN = JobKind("forecast-train", _train, schedule="04:10", by_day=False)
