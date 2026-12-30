# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from gridowl.core.errors import Problem
from gridowl.core.models import AuditLog, User
from gridowl.core.time import day_hours
from gridowl.forecast import api, service, training
from gridowl.forecast.jobs import FORECAST_ISSUE
from gridowl.forecast.models import ForecastRun, Method
from gridowl.forecast.tests.conftest import DAY, NOW, TODAY
from gridowl.jobs.registry import JobContext
from gridowl.metering.models import MeterReading, Quality, SettlementUnit
from gridowl.settings import Settings
from gridowl.weather.models import WeatherForecast
from sim.demo import weather

ISSUE = NOW + timedelta(hours=3, minutes=20)


@pytest.fixture
def forecasts(session: Session, demo_unit: SettlementUnit) -> None:
    """Weather forecasts issued on the last days and this morning."""
    assert demo_unit.id
    for n in range(12):
        issued = ISSUE - n * DAY - timedelta(minutes=20)
        frame = weather.forecast(issued, issued, issued + 5 * DAY)
        for stamp, row in zip(frame.index, frame.to_dict("records"), strict=True):
            values = {str(name): value for name, value in row.items()}
            session.add(WeatherForecast(site_id=1, issued_at=issued, hour=stamp, **values))
    session.commit()


def _context(session: Session, settings: Settings, unit: SettlementUnit) -> JobContext:
    return JobContext(session, settings, unit.organization_id, TODAY, ISSUE, False, {})


@pytest.mark.usefixtures("forecasts")
def test_daily_run(
    session: Session, user: User, demo_unit: SettlementUnit, settings: Settings
) -> None:
    training.train_unit(session, demo_unit, NOW, settings, user, rounds=100)
    # the days before, as the job would have done them
    for n in range(9, 0, -1):
        moment = ISSUE - n * DAY
        service.issue(session, demo_unit, moment, [TODAY - (n - 1) * DAY], settings)
    session.commit()

    context = _context(session, settings, demo_unit)
    assert FORECAST_ISSUE.function(context) == {"forecasts": 3, "fallbacks": 0}
    run = service.latest(session, demo_unit, TODAY + DAY)
    assert run is not None
    assert (run.method, run.reason, run.filled_share) == (Method.MODEL, None, 0.0)
    assert [value.hour for value in run.values] == day_hours(TODAY + DAY)
    assert run.correction != 1.0
    assert run.values[12].mwh == pytest.approx(run.values[12].uncorrected_mwh * run.correction)

    # the same inputs give the same forecast, and the first one stays
    [again] = service.issue(session, demo_unit, ISSUE, [TODAY + DAY], settings, user)
    session.commit()
    assert again.input_hash == run.input_hash
    assert [v.mwh for v in again.values] == [v.mwh for v in run.values]
    assert service.latest(session, demo_unit, TODAY + DAY) is again
    assert len(service.runs_of(session, demo_unit, TODAY + DAY)) == 2
    actions = select(AuditLog.action).where(AuditLog.object_type == "forecast_run")
    assert session.scalars(actions).all() == ["issue"]  # the person's, not the schedule's


@pytest.mark.usefixtures("forecasts")
def test_falls_back_and_says_so(
    session: Session, user: User, demo_unit: SettlementUnit, settings: Settings
) -> None:
    def issued(day: date = TODAY + DAY) -> tuple[Method, str | None]:
        [run] = service.issue(session, demo_unit, ISSUE, [day], settings)
        assert run.model_id is None
        assert run.correction == 1
        assert all(value.mwh > 0 for value in run.values)
        return run.method, run.reason

    assert issued() == (Method.WEEK_MEAN, "no_model")
    model = training.train_unit(session, demo_unit, NOW, settings, user, rounds=100)
    path = settings.model_dir / f"{model.members[0]['sha256']}.txt"
    path.rename(path.with_suffix(".away"))
    assert issued() == (Method.WEEK_MEAN, "model_missing")
    session.execute(delete(WeatherForecast))
    assert issued() == (Method.WEEK_MEAN, "no_weather")


def test_without_recent_readings_there_is_no_forecast(
    session: Session, demo_unit: SettlementUnit, settings: Settings
) -> None:
    later = ISSUE + 30 * DAY
    with pytest.raises(Problem) as caught:
        service.issue(session, demo_unit, later, service.delivery_days(later), settings)
    assert caught.value.code == "no_recent_readings"
    context = _context(session, settings, demo_unit)
    context.now = later
    assert FORECAST_ISSUE.function(context)["forecasts"] == 0
    assert context.error == "no_recent_readings"


@pytest.mark.usefixtures("forecasts")
def test_api(
    client: TestClient,
    session: Session,
    demo_unit: SettlementUnit,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def now() -> datetime:
        return ISSUE

    monkeypatch.setattr(api, "utc_now", now)
    body = {"settlement_unit_id": demo_unit.id, "day": str(TODAY + DAY)}
    answer = client.post("/api/forecast/runs", json=body)
    assert answer.status_code == 201
    assert (answer.json()["method"], answer.json()["reason"]) == ("week_mean", "no_model")
    listed = client.get("/api/forecast/runs", params=body).json()
    assert listed == [answer.json()]
    assert len(listed[0]["values"]) == 24

    for change, code in (
        ({"day": str(TODAY)}, "day_not_ahead"),
        ({"day": str(TODAY + 4 * DAY)}, "day_not_ahead"),
        ({"settlement_unit_id": 999}, "not_found"),
    ):
        refused = client.post("/api/forecast/runs", json=body | change)
        assert refused.json()["code"] == code
    assert len(session.scalars(select(ForecastRun)).all()) == 1


@pytest.mark.usefixtures("forecasts")
def test_errors_of_the_last_days(
    client: TestClient,
    session: Session,
    demo_unit: SettlementUnit,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def now() -> datetime:
        return ISSUE

    monkeypatch.setattr(api, "utc_now", now)
    for n in range(4, 0, -1):
        moment = ISSUE - n * DAY
        service.issue(session, demo_unit, moment, service.delivery_days(moment), settings)
    # made on the day itself: too late to count
    service.issue(session, demo_unit, ISSUE - DAY, [TODAY - DAY], settings)
    late = day_hours(TODAY - 2 * DAY)[5]
    r = MeterReading
    session.execute(
        update(r)
        .where(r.meter_id == 1, r.hour == late)
        .values(quality=Quality.FILLED, received_at=ISSUE - DAY)
    )
    session.commit()
    unit = {"settlement_unit_id": demo_unit.id}

    found = client.get("/api/forecast/accuracy", params=unit | {"days": 10}).json()
    assert [row["day"] for row in found["days"]] == [str(TODAY - n * DAY) for n in (3, 2, 1)]
    whole, partly, _ = found["days"]
    assert whole["mape"] == pytest.approx(found["mape"], rel=1)
    assert whole["actual_mwh"] is not None
    assert partly["actual_mwh"] is None  # an hour is a stand-in, the error is of the other 23
    assert partly["mape"] is not None
    assert len(found["by_hour"]) == 24
    assert None not in found["by_hour"]

    day = client.get(f"/api/forecast/days/{TODAY - 2 * DAY}", params=unit).json()
    assert (day["can_issue"], day["issues"]) == (False, 2)
    assert [hour["provisional"] for hour in day["hours"]].index(True) == 5
    assert all(hour["temperature"] is not None for hour in day["hours"])
    assert day["run"]["issued_at"].startswith(str((ISSUE - 3 * DAY).date()))
    ahead = client.get(f"/api/forecast/days/{TODAY + DAY}", params=unit).json()
    assert ahead["can_issue"]
    assert {hour["actual_mwh"] for hour in ahead["hours"]} == {None}

    assert client.get("/api/forecast/backtests", params=unit).json() == []
    empty = client.get("/api/forecast/accuracy", params=unit | {"days": 1}).json()
    assert len(empty["days"]) == 1
