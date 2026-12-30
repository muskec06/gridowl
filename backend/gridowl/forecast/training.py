# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Training of a settlement unit's model, and the registry of trained models."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.typing import NDArray
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from gridowl.core import audit, records
from gridowl.core.errors import Problem
from gridowl.core.models import User
from gridowl.core.time import market_day_period
from gridowl.forecast import ensemble, features
from gridowl.forecast.data import UnitData, collect
from gridowl.forecast.ensemble import Ensemble, Member
from gridowl.forecast.metrics import error
from gridowl.forecast.models import ForecastModel
from gridowl.metering import service as metering
from gridowl.metering.models import SettlementUnit
from gridowl.settings import Settings

DAY = timedelta(days=1)
HORIZONS = (1, 2, 3)
# known hours of the anchor day in training; the night features are scaled, so an issue with
# fewer known hours fits too
KNOWN_HOURS = features.NIGHT
HISTORY_DAYS = 4 * 365
HOLDOUT_DAYS = 28  # the last days test a model that has not seen them
MIN_DAYS = 90


@dataclass(frozen=True)
class TrainingSet:
    features: pd.DataFrame
    load: NDArray[np.float64]  # MWh of each row; stand-ins and gaps are left out
    first: date
    last: date


def training_set(
    data: UnitData, first: date, last: date, horizons: tuple[int, ...] = HORIZONS
) -> TrainingSet:
    """Rows for the delivery days first..last, each seen from every horizon."""
    inputs = data.inputs
    pairs: list[tuple[date, date]] = []
    for horizon in horizons:
        for n in range((last - first).days + 1):
            target = first + n * DAY
            anchor = target - horizon * DAY
            if (anchor - inputs.first).days * 24 + KNOWN_HOURS <= inputs.known_hours:
                pairs.append((target, anchor))
    frame = features.build(inputs, [p[0] for p in pairs], [p[1] for p in pairs], KNOWN_HOURS)
    settled = data.load["mwh"].where(data.load["filled"] == 0)
    load = settled.reindex(frame.index).to_numpy(dtype=np.float64)
    good = ensemble.usable(frame, load)
    return TrainingSet(frame[good], load[good], first, last)


def _store(settings: Settings, member: Member) -> dict[str, object]:
    """The file is named after its content, so a model can never change unnoticed."""
    settings.model_dir.mkdir(parents=True, exist_ok=True)
    path = _path(settings, member.sha256)
    if not path.exists():
        part = path.with_suffix(".part")
        part.write_text(member.text, encoding="utf-8")
        part.replace(path)
    return {"name": member.name, "ratio": member.ratio, "sha256": member.sha256}


def _path(settings: Settings, sha256: str) -> Path:
    return settings.model_dir / f"{sha256}.txt"


def load_ensemble(settings: Settings, model: ForecastModel) -> Ensemble:
    if model.features_version != features.VERSION:
        raise Problem("model_outdated", "the model was trained for other features")
    members: list[Member] = []
    for entry in model.members:
        path = _path(settings, str(entry["sha256"]))
        if not path.exists():
            raise Problem("model_missing", "a model file is missing")
        member = Member(str(entry["name"]), bool(entry["ratio"]), path.read_bytes().decode("utf-8"))
        if member.sha256 != entry["sha256"]:
            raise Problem("model_changed", "a model file is not the one that was trained")
        members.append(member)
    return Ensemble(members)


def active_model(session: Session, unit_id: int) -> ForecastModel | None:
    return session.scalar(
        select(ForecastModel).where(
            ForecastModel.settlement_unit_id == unit_id, ForecastModel.active
        )
    )


def newest_model(session: Session, unit_id: int) -> ForecastModel | None:
    m = ForecastModel
    return session.scalar(
        select(m).where(m.settlement_unit_id == unit_id).order_by(m.version.desc()).limit(1)
    )


def _set_active(session: Session, model: ForecastModel) -> None:
    m = ForecastModel
    session.execute(
        update(m)
        .where(m.settlement_unit_id == model.settlement_unit_id, m.active)
        .values(active=False)
    )
    model.active = True
    session.flush()


def activate(session: Session, model_id: int, user: User) -> ForecastModel:
    """Make an older (or newer) model the one that forecasts."""
    model = records.get_own(session, ForecastModel, model_id, user)
    if model.features_version != features.VERSION:
        raise Problem("model_outdated", "the model was trained for other features")
    before = active_model(session, model.settlement_unit_id)
    if before is not model:
        _set_active(session, model)
        audit.record(
            session,
            "activate",
            "forecast_model",
            model.id,
            user=user,
            before={"version": before.version} if before else None,
            after={"version": model.version},
        )
        session.commit()
    return model


def train_unit(
    session: Session,
    unit: SettlementUnit,
    now: datetime,
    settings: Settings,
    user: User | None = None,
    rounds: int | None = None,
) -> ForecastModel:
    """Train on everything known now. The model becomes active when a twin that has not seen the
    last four weeks forecasts them better than the same hour two days earlier."""
    rounds = rounds or ensemble.ROUNDS
    begin = metering.first_reading(session, unit)
    last = market_day_period(now)[0] - DAY
    if begin is None:
        raise Problem("no_history", "the unit has no readings")
    first = max(market_day_period(begin)[0] + DAY, last - HISTORY_DAYS * DAY)
    if (last - first).days < MIN_DAYS:
        raise Problem("short_history", f"fewer than {MIN_DAYS} days of readings")
    data = collect(session, unit, first - features.HISTORY_DAYS * DAY, last, now)
    session.commit()  # training takes minutes; hold no transaction meanwhile

    test_from = last - (HOLDOUT_DAYS - 1) * DAY
    past = training_set(data, first, test_from - DAY)
    test = training_set(data, test_from, last, horizons=(1,))
    if not len(past.load) or not len(test.load):
        raise Problem("short_history", "too few readings that are not stand-ins")
    threads = settings.forecast_threads
    twin = Ensemble(ensemble.fit(past.features, past.load, rounds=rounds, threads=threads))
    measured = error(twin.predict(test.features), test.load)
    naive = error(test.features["load_day_1"].to_numpy(dtype=np.float64), test.load)

    whole = training_set(data, first, last)
    members = ensemble.fit(whole.features, whole.load, rounds=rounds, threads=threads)
    newest = select(func.max(ForecastModel.version)).where(
        ForecastModel.settlement_unit_id == unit.id
    )
    model = ForecastModel(
        organization_id=unit.organization_id,
        settlement_unit_id=unit.id,
        version=(session.scalar(newest) or 0) + 1,
        trained_at=now,
        first_day=first,
        last_day=last,
        features_version=features.VERSION,
        data_hash=features.digest(whole.features),
        metrics={
            "rows": len(whole.load),
            "test_hours": measured.hours,
            "mape": round(measured.mape, 3),
            "bias": round(measured.bias, 3),
            "naive_mape": round(naive.mape, 3),
        },
        members=[_store(settings, member) for member in members],
        active=False,
    )
    session.add(model)
    session.flush()
    if measured.mape < naive.mape:
        _set_active(session, model)
    audit.record(
        session,
        "train",
        "forecast_model",
        model.id,
        user=user,
        organization_id=unit.organization_id,
        after={"version": model.version, "active": model.active, **model.metrics},
    )
    session.commit()
    return model
