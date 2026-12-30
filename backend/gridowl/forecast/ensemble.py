# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The three LightGBM members and their mean (docs/forecasting.md, "Design")."""

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd
from numpy.typing import NDArray

Array = NDArray[np.float64]
RATIO_BASE = "load_week_mean"


@dataclass(frozen=True)
class MemberSpec:
    name: str
    objective: str
    ratio: bool  # learns load / week mean instead of MWh


MEMBERS = (
    MemberSpec("l1", "regression_l1", ratio=False),
    MemberSpec("l1_ratio", "regression_l1", ratio=True),
    MemberSpec("l2", "regression", ratio=False),
)
ROUNDS = 400
PARAMETERS: dict[str, Any] = {
    "learning_rate": 0.06,
    "num_leaves": 48,
    "min_data_in_leaf": 30,
    "bagging_fraction": 0.8,
    "bagging_freq": 1,
    "feature_fraction": 0.8,
    "seed": 42,
    # the same data gives the same trees
    "deterministic": True,
    "force_row_wise": True,
    "verbosity": -1,
}


@dataclass(frozen=True)
class Member:
    name: str
    ratio: bool
    text: str  # LightGBM's own model format

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.text.encode()).hexdigest()


def usable(features: pd.DataFrame, load: Array) -> NDArray[np.bool_]:
    """Rows that can be learned from: a known load and a week to compare it with."""
    base = features[RATIO_BASE].to_numpy(dtype=np.float64)
    return ~np.isnan(load) & (base > 0)


def fit(
    features: pd.DataFrame, load: Array, *, rounds: int = ROUNDS, threads: int = 2
) -> list[Member]:
    base = features[RATIO_BASE].to_numpy(dtype=np.float64)
    members: list[Member] = []
    for spec in MEMBERS:
        data = lgb.Dataset(features, load / base if spec.ratio else load)
        parameters = PARAMETERS | {"objective": spec.objective, "num_threads": threads}
        booster = lgb.train(  # pyright: ignore[reportUnknownMemberType]
            parameters, data, num_boost_round=rounds
        )
        members.append(Member(spec.name, spec.ratio, booster.model_to_string()))
    return members


class Ensemble:
    def __init__(self, members: Sequence[Member]) -> None:
        self._members = [(m.ratio, lgb.Booster(model_str=m.text)) for m in members]

    def predict(self, features: pd.DataFrame) -> Array:
        """MWh per row, never negative."""
        base = features[RATIO_BASE].to_numpy(dtype=np.float64)
        parts: list[Array] = []
        for ratio, booster in self._members:
            if booster.feature_name() != list(features.columns):
                raise ValueError("the model was trained on other features")
            raw = np.asarray(booster.predict(features), dtype=np.float64)
            parts.append(raw * base if ratio else raw)
        return np.clip(np.mean(parts, axis=0), 0, None)
