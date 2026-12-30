# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.core.errors import Problem
from gridowl.core.models import AuditLog, User
from gridowl.core.time import day_start
from gridowl.forecast import ensemble, features, training
from gridowl.forecast.data import collect
from gridowl.forecast.jobs import FORECAST_TRAIN
from gridowl.forecast.metrics import error
from gridowl.forecast.models import ForecastModel
from gridowl.jobs.registry import JobContext
from gridowl.metering import readings
from gridowl.metering.models import Meter, Quality, SettlementUnit
from gridowl.metering.readings import HourValue
from gridowl.settings import Settings
from gridowl.weather.models import WeatherActual
from sim.demo import consumption, weather
from sim.demo.seed import seed_master_data

DAY = timedelta(days=1)
FIRST, TODAY = date(2025, 11, 1), date(2026, 3, 15)
NOW = day_start(TODAY) + timedelta(hours=4)
ROUNDS = 100


@pytest.fixture
def user(sign_in: SignIn) -> User:
    return sign_in()


@pytest.fixture
def unit(session: Session, user: User, settings: Settings) -> SettlementUnit:
    """The demo portfolio, reduced to two meters, with four and a half months of history."""
    seed_master_data(session, user, settings)
    start, end = day_start(FIRST), day_start(TODAY)
    for meter in session.scalars(select(Meter).where(Meter.id <= 5)).all():
        if meter.id > 2:
            meter.active = False
            continue
        frame = consumption.consumption(meter.external_id, start, end)
        stamps = pd.DatetimeIndex(frame.index)
        values = [
            HourValue(stamp.to_pydatetime(), kwh / 1000, 0.0, Quality.MEASURED)
            for stamp, kwh in zip(stamps, frame["consumption_kwh"], strict=True)
        ]
        readings.store(session, meter, values, "excel")
    air = weather.archive(start, end)
    rows = [
        {
            "site_id": 1,
            "hour": stamp.to_pydatetime(),
            "received_at": NOW,
            **{str(k): v for k, v in values.items()},
        }
        for stamp, values in zip(pd.DatetimeIndex(air.index), air.to_dict("records"), strict=True)
    ]
    session.execute(insert(WeatherActual), rows)
    session.commit()
    return session.scalars(
        select(SettlementUnit).where(SettlementUnit.name == "Demo Portfolio")
    ).one()


def test_train_twice_and_go_back(
    client: TestClient, session: Session, user: User, unit: SettlementUnit, settings: Settings
) -> None:
    model = training.train_unit(session, unit, NOW, settings, user, rounds=ROUNDS)
    assert (model.version, model.active) == (1, True)
    assert (model.first_day, model.last_day) == (FIRST + DAY, TODAY - DAY)
    assert model.metrics["mape"] < model.metrics["naive_mape"]

    again = training.train_unit(session, unit, NOW, settings, user, rounds=ROUNDS)
    assert (again.version, again.active) == (2, True)
    assert again.members == model.members  # the same data gives the same trees
    assert again.data_hash == model.data_hash
    assert len(list(settings.model_dir.iterdir())) == 3

    answer = client.post(f"/api/forecast/models/{model.id}/activate")
    assert answer.json()["active"]
    listed = client.get("/api/forecast/models").json()
    assert [(m["version"], m["active"]) for m in listed] == [(2, False), (1, True)]
    actions = select(AuditLog.action).where(AuditLog.object_type == "forecast_model")
    assert sorted(session.scalars(actions)) == ["activate", "train", "train"]

    # a file that is not the trained one is refused
    session.refresh(model)
    path = settings.model_dir / f"{model.members[0]['sha256']}.txt"
    path.write_text(path.read_text() + "\n")
    with pytest.raises(Problem, match="not the one"):
        training.load_ensemble(settings, model)


def test_a_worse_model_is_kept_but_not_used(
    session: Session, user: User, unit: SettlementUnit, settings: Settings
) -> None:
    good = training.train_unit(session, unit, NOW, settings, user, rounds=ROUNDS)
    weak = training.train_unit(session, unit, NOW, settings, user, rounds=5)
    assert weak.metrics["mape"] > weak.metrics["naive_mape"]
    session.refresh(good)
    assert (good.active, weak.active) == (True, False)


def test_job_trains_once_a_month(
    session: Session,
    user: User,
    unit: SettlementUnit,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ensemble, "ROUNDS", 5)

    def trained(now: datetime, by: User | None = None) -> int:
        organization_id = unit.organization_id
        context = JobContext(session, settings, organization_id, now.date(), now, False, {}, by)
        counts = FORECAST_TRAIN.function(context)
        assert context.error is None
        return counts["trained"]

    assert trained(NOW) == 1
    assert trained(NOW + DAY) == 0
    assert trained(NOW + DAY, user) == 1  # asked for by a person
    assert trained(NOW + 20 * DAY) == 1  # the next month


def test_stand_ins_are_not_learned(session: Session, unit: SettlementUnit) -> None:
    def rows() -> training.TrainingSet:
        data = collect(session, unit, FIRST, TODAY - DAY, NOW)
        return training.training_set(data, FIRST + 20 * DAY, TODAY - DAY)

    whole = rows()
    late = day_start(date(2026, 2, 3))
    r = readings.MeterReading
    session.query(r).filter(r.meter_id == 1, r.hour >= late, r.hour < late + DAY).delete()
    fills = [HourValue(late + timedelta(hours=n), 9.0, 0.0, Quality.FILLED) for n in range(12)]
    readings.store(session, session.get_one(Meter, 1), fills, "fill")
    session.commit()
    fewer = rows()
    # half the day is filled, half is missing: none of it is a target, from any horizon
    assert len(whole.load) - len(fewer.load) == 24 * 3
    assert not ((fewer.features.index >= late) & (fewer.features.index < late + DAY)).any()


def test_too_little_history(
    session: Session, unit: SettlementUnit, settings: Settings, user: User
) -> None:
    with pytest.raises(Problem) as caught:
        training.train_unit(session, unit, day_start(FIRST + 60 * DAY), settings, user)
    assert caught.value.code == "short_history"
    assert session.scalar(select(ForecastModel.id)) is None


def test_other_features_are_refused() -> None:
    frame = pd.DataFrame(1.0, index=range(200), columns=features.FEATURES)
    frame["hour"] = np.arange(200) % 24
    load = frame["hour"].to_numpy(dtype=np.float64) + 1
    model = ensemble.Ensemble(ensemble.fit(frame, load, rounds=5))
    assert model.predict(frame).shape == (200,)
    with pytest.raises(ValueError, match="other features"):
        model.predict(frame[features.FEATURES[::-1]])


def test_error() -> None:
    nan = float("nan")
    result = error(np.array([11.0, 18.0, nan, 5.0]), np.array([10.0, 20.0, 5.0, 0.0]))
    assert (round(result.mape, 6), round(result.bias, 6), result.hours) == (10, -3.333333, 2)
