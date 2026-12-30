# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.core.time import day_start
from gridowl.forecast import backtest, bias
from gridowl.forecast.data import UnitData
from gridowl.forecast.models import Backtest, DayType
from gridowl.metering.models import SettlementUnit
from gridowl.settings import Settings
from sim.demo.backtest import demo_source
from sim.demo.seed import seed_master_data

DAY = timedelta(days=1)
BEGIN, FIRST, LAST = date(2025, 9, 1), date(2026, 3, 18), date(2026, 3, 24)
NOW = day_start(date(2026, 6, 1))


def test_correction() -> None:
    today = date(2026, 3, 10)
    said = {today - n * DAY: 100.0 for n in range(1, 11)}
    seen = {today - n * DAY: 110.0 for n in range(2, 11)}  # yesterday is not settled
    factor, used = bias.factor(seen, said, today)
    assert factor == pytest.approx(1.05)
    assert sorted(used) == [today - n * DAY for n in range(7, 1, -1)]
    assert bias.factor(dict(list(seen.items())[:2]), said, today) == (1.0, [])
    assert bias.factor(dict.fromkeys(seen, 900.0), said, today)[0] == 1.25


def test_replay_asks_only_for_what_was_known() -> None:
    asked: list[tuple[date, datetime]] = []

    def source(first: date, last: date, moment: datetime) -> UnitData:
        asked.append((last, moment))
        return demo_source(first, last, moment)

    result = backtest.run(source, BEGIN, FIRST, LAST, NOW, rounds=60)
    issues = [(last, moment) for last, moment in asked[:-1] if last >= moment.date()]
    assert len(issues) == 7 + 10  # and the days before, for the correction
    assert all(moment == day_start(last - DAY) + backtest.ISSUE for last, moment in issues)
    trainings = [moment for last, moment in asked[:-1] if last < moment.date()]
    assert trainings == [day_start(date(2026, 3, 1)) + backtest.TRAIN]

    frame = result.hours
    assert len(frame) == 7 * 24
    assert not frame.isna().any().any()
    # what the simple method says is the reading of two days before
    before = demo_source(FIRST - 2 * DAY, LAST, NOW).load["mwh"]
    assert np.allclose(frame["last_day"], before.iloc[: len(frame)])

    summary = backtest.summarize(result)
    assert summary["methods"]["forecast"]["hours"] == 7 * 24
    assert [h["hours"] for h in summary["by_hour"]] == [7] * 24
    assert summary["by_day_type"]["first_day"]["hours"] == 24
    assert sum(k["hours"] for k in summary["by_day_type"].values()) == 7 * 24


def test_summary_leaves_out_what_is_not_settled(
    session: Session, sign_in: SignIn, settings: Settings
) -> None:
    index = pd.date_range(day_start(FIRST), periods=48, freq="h")
    frame = pd.DataFrame(dict.fromkeys(backtest.METHODS, 11.0), index=index)
    frame.insert(0, "actual", 10.0)
    frame.loc[index < index[2], "actual"] = np.nan
    types = {FIRST: DayType.NORMAL, FIRST + DAY: DayType.EVE}
    summary = backtest.summarize(backtest.Result(frame, types))
    assert summary["methods"]["forecast"] == {
        "mape": 10.0,
        "daily_mape": 10.0,  # of the one complete day
        "bias": 10.0,
        "hours": 46,
    }
    assert summary["improvement"] == 0

    user = sign_in()
    seed_master_data(session, user, settings)
    unit = session.scalars(select(SettlementUnit)).all()[0]
    row = backtest.store(session, unit, FIRST, LAST, 1, NOW, summary)
    session.expire_all()
    assert session.get_one(Backtest, row.id).results == summary
