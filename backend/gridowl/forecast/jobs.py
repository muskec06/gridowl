# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Scheduled work of the forecast module."""

from gridowl.core.errors import Problem
from gridowl.core.time import market_day_period
from gridowl.forecast import service, training
from gridowl.forecast.models import Method
from gridowl.jobs.registry import JobContext, JobKind


def _train(context: JobContext) -> dict[str, int]:
    """New models once a month; started by hand, always."""
    session = context.session
    counts = {"trained": 0, "activated": 0}
    month = market_day_period(context.now)[0].replace(day=1)
    for unit in service.units(session, context.organization_id):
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


def _issue(context: JobContext) -> dict[str, int]:
    """Tomorrow and the two days after it, for every consumption unit."""
    session = context.session
    counts = {"forecasts": 0, "fallbacks": 0}
    days = service.delivery_days(context.now)
    for unit in service.units(session, context.organization_id):
        try:
            runs = service.issue(session, unit, context.now, days, context.settings, context.user)
        except Problem as problem:
            session.rollback()
            context.fail(problem.code, f"{unit.name}: {problem}")
            continue
        session.commit()
        counts["forecasts"] += len(runs)
        counts["fallbacks"] += sum(run.method is not Method.MODEL for run in runs)
        first = runs[0]
        how = f"model version {first.model.version}" if first.model else f"mean ({first.reason})"
        total = ", ".join(f"{r.day} {sum(v.mwh for v in r.values):.2f} MWh" for r in runs)
        context.log(f"{unit.name}: {how}, correction {first.correction:.3f}, {total}")
    return counts


# after the weather of 07:10, and again shortly before the offer
FORECAST_ISSUE = JobKind("forecast-issue", _issue, schedule="07:30, 10:30", by_day=False)
