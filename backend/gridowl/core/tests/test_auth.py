# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import PASSWORD, SignIn
from gridowl.core.auth import COOKIE, LoginThrottle, hash_password
from gridowl.core.models import AuditLog, AuthSession, Organization, OrganizationKind, Role, User
from gridowl.seed import seed_admin

PUBLIC = {"/api/health", "/api/login", "/api/logout"}


def _actions(session: Session) -> list[str]:
    session.expire_all()
    return list(session.scalars(select(AuditLog.action).order_by(AuditLog.id)))


def test_login_me_logout(client: TestClient, session: Session, sign_in: SignIn) -> None:
    sign_in(Role.OPERATOR)
    me = client.get("/api/me").json()
    assert me["role"] == "operator"
    assert me["organization"]["name"] == "Demo Supply"
    assert "password_hash" not in me
    assert client.post("/api/logout").status_code == 204
    assert client.get("/api/me").status_code == 401
    assert _actions(session) == ["login", "logout"]


def test_logout_ends_the_session_on_the_server(client: TestClient, sign_in: SignIn) -> None:
    sign_in()
    token = client.cookies[COOKIE]
    client.post("/api/logout")
    assert client.get("/api/me", headers={"Cookie": f"{COOKIE}={token}"}).status_code == 401


def test_cookie_is_protected(client: TestClient, sign_in: SignIn) -> None:
    user = sign_in()
    response = client.post("/api/login", json={"email": user.email, "password": PASSWORD})
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=strict" in cookie


@pytest.mark.parametrize("email", ["admin@example.com", "nobody@example.com"])
def test_wrong_credentials(
    client: TestClient, session: Session, sign_in: SignIn, email: str
) -> None:
    sign_in()
    response = client.post("/api/login", json={"email": email, "password": "wrong"})
    assert response.status_code == 401
    assert response.json() == {"detail": "wrong e-mail or password"}
    assert _actions(session)[-1] == "login_failed"


def test_repeated_failures_are_throttled(client: TestClient, sign_in: SignIn) -> None:
    user = sign_in()
    for _ in range(10):
        client.post("/api/login", json={"email": user.email, "password": "wrong"})
    response = client.post("/api/login", json={"email": user.email, "password": PASSWORD})
    assert response.status_code == 429


def test_throttle_forgets_old_failures() -> None:
    throttle = LoginThrottle(limit=1, window_seconds=-1)
    throttle.failed("a")
    assert not throttle.blocked("a")


@pytest.mark.parametrize(
    ("column", "age"),
    [("last_used_at", timedelta(hours=13)), ("created_at", timedelta(days=8))],
)
def test_sessions_expire(
    client: TestClient, session: Session, sign_in: SignIn, column: str, age: timedelta
) -> None:
    sign_in()
    row = session.scalars(select(AuthSession)).one()
    setattr(row, column, getattr(row, column) - age)
    session.commit()
    assert client.get("/api/me").status_code == 401


def test_deactivated_user_is_out_at_once(
    client: TestClient, session: Session, sign_in: SignIn
) -> None:
    user = sign_in()
    user.active = False
    session.commit()
    assert client.get("/api/me").status_code == 401


def test_every_endpoint_needs_a_user(app: FastAPI, client: TestClient) -> None:
    checked = 0
    for path, methods in app.openapi()["paths"].items():
        if path in PUBLIC:
            continue
        for method in methods:
            url = path.replace("{", "").replace("}", "")
            assert client.request(method.upper(), url).status_code == 401, (method, path)
            checked += 1
    assert checked


@pytest.mark.parametrize("role", [Role.OPERATOR, Role.VIEWER])
def test_users_list_is_for_admins(client: TestClient, sign_in: SignIn, role: Role) -> None:
    sign_in(role)
    assert client.get("/api/users").status_code == 403


def test_users_list_is_limited_to_the_organization(
    client: TestClient, session: Session, sign_in: SignIn, password_hash: str
) -> None:
    other = Organization(name="Other", kind=OrganizationKind.GENERATOR)
    session.add(other)
    session.flush()
    session.add(
        User(
            organization_id=other.id,
            email="other@example.com",
            name="Other",
            password_hash=password_hash,
            role=Role.ADMIN,
        )
    )
    sign_in()
    assert [u["email"] for u in client.get("/api/users").json()] == ["admin@example.com"]


def test_seed_creates_one_admin_only(session: Session) -> None:
    arguments = ("Demo", OrganizationKind.SUPPLIER, " Admin@Example.com ", PASSWORD)
    user = seed_admin(session, *arguments)
    assert user is not None
    assert (user.email, user.role) == ("admin@example.com", Role.ADMIN)
    assert seed_admin(session, *arguments) is None
    assert _actions(session) == ["seed"]


def test_short_password_is_refused() -> None:
    with pytest.raises(ValueError, match="12"):
        hash_password("short")
