# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.connectors.models import ConnectorAccount
from gridowl.core.models import AuditLog, Role

ACCOUNT = {
    "name": "Portal B",
    "kind": "aril",
    "base_url": "http://sim/portal-b",
    "user_name": "demo",
    "password": "demo",
}
SOLAR = {"name": "Solar", "external_id": "80000002", "kind": "generation", "source": "aril"}


def _create(client: TestClient, **changes: Any) -> dict[str, Any]:
    response = client.post("/api/connector-accounts", json=ACCOUNT | changes)
    assert response.status_code == 201, response.text
    return response.json()


def test_the_password_is_stored_encrypted_and_never_shown(
    client: TestClient, session: Session, sign_in: SignIn
) -> None:
    sign_in()
    created = _create(client, password="very-secret")
    row = session.scalars(select(ConnectorAccount)).one()
    assert "very-secret" not in row.secret
    logs = session.scalars(select(AuditLog).where(AuditLog.object_type == "connector_account"))
    shown = [created, client.get("/api/connector-accounts").json(), *[log.after for log in logs]]
    assert "very-secret" not in str(shown)
    assert row.secret not in str(shown)


def test_password_is_kept_when_not_given(
    client: TestClient, session: Session, sign_in: SignIn, sim_http: TestClient
) -> None:
    sign_in()
    url = f"/api/connector-accounts/{_create(client)['id']}"
    assert client.put(url, json=ACCOUNT | {"password": None, "name": "New"}).status_code == 200
    assert len(client.post(f"{url}/test").json()) == 2
    # but it is not sent to another address
    moved = ACCOUNT | {"password": None, "base_url": "http://sim/portal-a"}
    assert client.put(url, json=moved).json()["code"] == "password_again"


@pytest.mark.parametrize("url", ["http://example.com/x", "ftp://sim/x", "http://sim@evil/x", "sim"])
def test_other_hosts_are_refused(client: TestClient, sign_in: SignIn, url: str) -> None:
    sign_in()
    response = client.post("/api/connector-accounts", json=ACCOUNT | {"base_url": url})
    assert (response.status_code, response.json()["code"]) == (422, "connector_host")


def test_health_follows_the_last_use(
    client: TestClient, sign_in: SignIn, sim_http: TestClient
) -> None:
    sign_in()
    account = _create(client, password="wrong")
    url = f"/api/connector-accounts/{account['id']}"
    failed = client.post(f"{url}/test")
    assert (failed.status_code, failed.json()["code"]) == (502, "connector_login")
    [row] = client.get("/api/connector-accounts").json()
    assert (row["last_error"], row["last_ok_at"]) == ("connector_login", None)
    client.put(url, json=ACCOUNT)
    assert client.post(f"{url}/test").status_code == 200
    [row] = client.get("/api/connector-accounts").json()
    assert row["last_ok_at"] > row["last_error_at"]


def test_operators_do_not_manage_accounts(client: TestClient, sign_in: SignIn) -> None:
    sign_in(Role.OPERATOR)
    assert client.post("/api/connector-accounts", json=ACCOUNT).status_code == 403


def test_sync_stores_the_portals_readings(
    client: TestClient, session: Session, sign_in: SignIn, sim_http: TestClient
) -> None:
    sign_in()
    account = _create(client)
    body = SOLAR | {"connector_account_id": account["id"]}
    meter = client.post("/api/meters", json=body).json()
    days = {"first": "2026-04-08", "last": "2026-04-10"}
    url = f"/api/meters/{meter['id']}/sync"
    assert client.post(url, json=days).json() == {"new": 55, "changed": 0, "unchanged": 0}
    assert client.post(url, json=days).json() == {"new": 0, "changed": 0, "unchanged": 55}
    query = {"from": "2026-04-08", "to": "2026-04-08", "step": "day"}
    [day] = client.get(f"/api/meters/{meter['id']}/readings", params=query).json()
    assert day["complete"]
    assert day["generation_mwh"] > 1
    syncs = session.scalars(select(AuditLog).where(AuditLog.action == "sync")).all()
    assert len(syncs) == 1


def test_sync_needs_an_enabled_connection(
    client: TestClient, sign_in: SignIn, sim_http: TestClient
) -> None:
    sign_in()
    meter = client.post("/api/meters", json=SOLAR).json()
    days = {"first": "2026-04-08", "last": "2026-04-08"}
    url = f"/api/meters/{meter['id']}"
    assert client.post(f"{url}/sync", json=days).json()["code"] == "no_connection"
    account = _create(client, enabled=False)
    client.put(url, json=SOLAR | {"connector_account_id": account["id"]})
    assert client.post(f"{url}/sync", json=days).json()["code"] == "connector_disabled"


GOP = ACCOUNT | {"name": "GÖP", "kind": "gop", "base_url": "http://sim/gop"}


def test_a_market_account_is_tested_by_signing_in(
    client: TestClient, sign_in: SignIn, sim_http: TestClient
) -> None:
    sign_in()
    account = client.post("/api/connector-accounts", json=GOP).json()
    url = f"/api/connector-accounts/{account['id']}"
    answer = client.post(f"{url}/test")
    assert (answer.status_code, answer.json()) == (200, [])
    # the kept ticket does not hide that the password is wrong now
    client.put(url, json=GOP | {"password": "wrong"})
    assert client.post(f"{url}/test").json()["code"] == "connector_login"
    [row] = client.get("/api/connector-accounts").json()
    assert row["last_error"] == "connector_login"


def test_a_participant_has_one_market_connection(client: TestClient, sign_in: SignIn) -> None:
    sign_in()
    url = "/api/connector-accounts"
    unnamed = client.post(url, json=GOP | {"mode": "approve"}).json()
    assert (unnamed["code"], unnamed["field"]) == ("party_missing", "party_id")
    portal = client.post(url, json=ACCOUNT | {"mode": "approve"}).json()
    assert (portal["code"], portal["field"]) == ("mode_kind", "mode")
    [mine, other] = [
        {"party_id": client.post("/api/parties", json={"name": name}).json()["id"]}
        for name in ("Demo Supply", "Demo Generation")
    ]
    first = client.post(url, json=GOP | mine | {"mode": "approve"}).json()
    assert first["mode"] == "approve"
    again = client.post(url, json=GOP | mine | {"name": "Second"}).json()
    assert (again["code"], again["field"]) == ("one_market", "party_id")
    assert client.post(url, json=GOP | other | {"name": "Second"}).json()["mode"] == "prepare"
    assert client.put(f"{url}/{first['id']}", json=GOP | mine).json()["mode"] == "prepare"


def test_the_system_operator_is_tried_by_reading(
    client: TestClient, sign_in: SignIn, sim_http: TestClient
) -> None:
    sign_in()
    url = "/api/connector-accounts"
    party = client.post("/api/parties", json={"name": "Demo", "role": "generator"}).json()
    assert party["role"] == "generator"
    named = {"party_id": party["id"], "mode": "approve"}
    tpys = {"name": "TPYS", "kind": "tpys", "base_url": "http://sim/tpys/dgp"}
    account = client.post(url, json=GOP | tpys | named).json()
    assert account["mode"] == "approve"
    assert client.post(url, json=GOP | named).status_code == 201  # another system, same party
    assert client.post(f"{url}/{account['id']}/test").json() == []
    client.put(f"{url}/{account['id']}", json=GOP | tpys | named | {"password": "wrong"})
    assert client.post(f"{url}/{account['id']}/test").json()["code"] == "connector_login"


def test_the_kinds_do_not_mix(client: TestClient, sign_in: SignIn, sim_http: TestClient) -> None:
    sign_in()
    account = _create(client)
    url = f"/api/connector-accounts/{account['id']}"
    # the stored password belongs to the portal, not to EPİAŞ
    changed = ACCOUNT | {"kind": "gop", "password": None}
    assert client.put(url, json=changed).json()["code"] == "password_again"
    market = client.post("/api/connector-accounts", json=GOP).json()
    body = SOLAR | {"connector_account_id": market["id"]}
    answer = client.post("/api/meters", json=body)
    assert (answer.status_code, answer.json()["code"]) == (422, "connector_kind")
    # a portal that becomes a market account keeps its meters, but gives no readings
    meter = client.post("/api/meters", json=SOLAR | {"connector_account_id": account["id"]}).json()
    assert client.put(url, json=ACCOUNT | {"kind": "gop"}).status_code == 200
    days = {"first": "2026-04-08", "last": "2026-04-08"}
    answer = client.post(f"/api/meters/{meter['id']}/sync", json=days)
    assert answer.json()["code"] == "connector_kind"
