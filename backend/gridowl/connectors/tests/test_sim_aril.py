# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from sim.app import create_app
from sim.aril.app import PASSWORD, PREFIX, USER

HYDRO = 80000001


class FakeClock:
    def __init__(self) -> None:
        self.now = datetime(2026, 4, 10, 6, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def portal(clock: FakeClock) -> TestClient:
    return TestClient(create_app(clock))


def _token(portal: TestClient, name: str = "portal-a") -> str:
    body = {"UserCode": USER, "Password": PASSWORD}
    response = portal.put(f"/{name}{PREFIX}/generate-token", json=body)
    assert response.status_code == 201
    return response.json()


def _call(
    portal: TestClient, token: str, service: str, body: dict[str, Any], name: str = "portal-a"
) -> tuple[int, Any]:
    response = portal.post(
        f"/{name}{PREFIX}/proxy-aril/{service}", json=body, headers={"aril-service-token": token}
    )
    return response.status_code, response.json()


def _query(**changes: Any) -> dict[str, Any]:
    query = {"OwnerSerno": HYDRO, "OwnerType": 15}
    return query | {"StartDate": "20260409000000", "EndDate": "20260411000000"} | changes


def test_wrong_login(portal: TestClient) -> None:
    body = {"UserCode": USER, "Password": "şifre"}
    assert portal.put(f"/portal-a{PREFIX}/generate-token", json=body).status_code == 400


def test_token_lives_20_minutes_after_the_last_call(portal: TestClient, clock: FakeClock) -> None:
    token = _token(portal)
    page = {"PageNumber": 1, "PageSize": 10}
    for minutes, expected in ((15, 200), (15, 200), (21, 401)):
        clock.now += timedelta(minutes=minutes)
        assert _call(portal, token, "GetCustomerPortalSubscriptions", page)[0] == expected


def test_subscriptions_are_paged(portal: TestClient) -> None:
    token = _token(portal, "portal-b")
    pages = [
        _call(
            portal,
            token,
            "GetCustomerPortalSubscriptions",
            {"PageNumber": number, "PageSize": 1},
            "portal-b",
        )[1]["ResultList"]
        for number in (1, 2, 3)
    ]
    assert [len(page) for page in pages] == [1, 1, 0]
    assert [page[0]["DefinitionType"] for page in pages[:2]] == [15, 2]


def test_hourly_rows_stop_at_the_newest_arrived_hour(portal: TestClient) -> None:
    status, answer = _call(portal, _token(portal), "GetOwnerConsumptions", _query())
    rows = answer["ResultList"]
    assert status == 200
    assert rows[0]["Pd"] == 20260409000000
    # now is 09:00 local, readings need two hours: the last full hour is 06:00
    assert rows[-1]["Pd"] == 20260410060000
    assert len(rows) == 24 + 7
    assert max(row["Gn"] for row in rows) > 0


@pytest.mark.parametrize(
    ("service", "changes", "expected"),
    [
        ("Unknown", {}, 400),
        ("GetOwnerConsumptions", {"OwnerSerno": 1}, 403),
        ("GetOwnerConsumptions", {"OwnerType": 2}, 409),
        ("GetOwnerConsumptions", {"StartDate": "yesterday"}, 409),
        ("GetOwnerConsumptions", {"EndDate": "20260409000000"}, 409),
    ],
)
def test_errors(portal: TestClient, service: str, changes: dict[str, Any], expected: int) -> None:
    assert _call(portal, _token(portal), service, _query(**changes))[0] == expected


def test_estimated_rows_are_marked(portal: TestClient) -> None:
    query = _query(StartDate="20250101000000", EndDate="20260101000000")
    rows = _call(portal, _token(portal), "GetOwnerConsumptions", query)[1]["ResultList"]
    marked = [row for row in rows if row["St"] == 1]
    assert 0 < len(marked) < 100
    assert all(row["Addgn"] == row["Gn"] for row in marked)
