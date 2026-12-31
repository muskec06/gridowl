# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import date, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.core.models import AuditLog, Role
from gridowl.core.time import day_start
from gridowl.market import api, parameters
from gridowl.market.models import ParameterKind
from gridowl.market.parameters import Parameter, Rules

TODAY, DAY = date(2026, 5, 10), timedelta(days=1)
URL = "/api/market-parameters"


@pytest.fixture
def host(client: TestClient, sign_in: SignIn, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    def now() -> datetime:
        return day_start(TODAY) + timedelta(hours=11)

    monkeypatch.setattr(api, "utc_now", now)
    monkeypatch.setattr(parameters, "utc_now", now)
    sign_in(Role.ADMIN)
    return client


def _body(value: float, day: date = TODAY + DAY, kind: str = "day_ahead_max") -> dict[str, Any]:
    return {"kind": kind, "valid_from": str(day), "value": value, "source": "decision 1"}


def _limits(session: Session, day: date) -> tuple[float, float] | None:
    session.rollback()
    return parameters.rules(session).price_limits(day)


@pytest.mark.parametrize(
    ("day", "limits"),
    [
        (date(2025, 12, 31), None),
        (date(2026, 1, 1), (0, 3400)),
        (date(2026, 4, 3), (0, 3400)),
        (date(2026, 4, 4), (0, 4500)),
        (date(2026, 12, 31), (0, 4500)),
        (date(2027, 1, 1), (0, 7500)),
    ],
)
def test_the_limits_gridowl_comes_with(day: date, limits: tuple[float, float] | None) -> None:
    assert Rules().price_limits(day) == limits


def test_an_added_number_goes_before_a_built_in_one() -> None:
    kind, day = ParameterKind.DAY_AHEAD_MAX, date(2027, 1, 1)
    rules = Rules([Parameter(kind, day, 7000, "corrected")])
    assert rules.price_limits(day) == (0, 7000)
    assert len(rules.rows) == len(parameters.BUILT_IN)


def test_a_number_from_a_day_on(host: TestClient, session: Session) -> None:
    assert host.post(URL, json=_body(5000)).status_code == 204
    assert _limits(session, TODAY) == (0, 4500)
    assert _limits(session, TODAY + DAY) == (0, 5000)
    assert _limits(session, date(2027, 1, 1)) == (0, 7500)
    assert host.post(URL, json=_body(5100)).json()["code"] == "parameter_exists"
    rows = [row for row in host.get(URL).json() if row["kind"] == "day_ahead_max"]
    seen = [(row["value"], row["in_force"], row["removable"]) for row in rows]
    assert seen == [
        (7500, False, False),
        (5000, False, True),
        (4500, True, False),
        (3400, False, False),
    ]
    assert host.delete(f"{URL}/{rows[1]['id']}").status_code == 204
    assert host.delete(f"{URL}/{rows[1]['id']}").status_code == 404
    assert _limits(session, TODAY + DAY) == (0, 4500)
    log = select(AuditLog.action).where(AuditLog.object_type == "market_parameter")
    assert session.scalars(log.order_by(AuditLog.id)).all() == ["create", "delete"]


def test_past_days_keep_their_numbers(
    host: TestClient, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert host.post(URL, json=_body(5000, TODAY - DAY)).json()["code"] == "parameter_past"
    assert host.post(URL, json=_body(5000, TODAY)).status_code == 204
    [row] = [row for row in host.get(URL).json() if row["id"]]

    def later() -> datetime:
        return day_start(TODAY + DAY)

    monkeypatch.setattr(parameters, "utc_now", later)
    assert host.delete(f"{URL}/{row['id']}").json()["code"] == "parameter_past"
    assert _limits(session, TODAY) == (0, 5000)


def test_numbers_that_cannot_be(host: TestClient) -> None:
    low = _body(5000, kind="day_ahead_min")
    assert host.post(URL, json=low).json()["code"] == "parameter_order"
    # fine at first, but above the limit that comes later
    assert host.post(URL, json=_body(9000)).status_code == 204
    assert host.post(URL, json=low | {"value": 8000}).json()["code"] == "parameter_order"
    assert host.post(URL, json=_body(6, kind="same_way")).status_code == 422
    assert host.post(URL, json=_body(-1)).status_code == 422
