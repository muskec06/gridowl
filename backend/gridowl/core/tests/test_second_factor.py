# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
import base64
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl import organizations
from gridowl.conftest import PASSWORD, SignIn
from gridowl.core import second_factor
from gridowl.core.models import AuditLog, RecoveryCode, Role, User
from gridowl.core.second_factor import code_at
from gridowl.settings import Settings

ON = "/api/me/second-factor"


class Phone:
    """An authenticator app beside a clock that the test moves."""

    def __init__(self) -> None:
        self.now = datetime(2026, 3, 10, 9, 0, 5, tzinfo=UTC)
        self.secret = ""

    def code(self, steps: int = 0) -> str:
        return code_at(self.secret, int(self.now.timestamp()) // 30 + steps)

    def next(self) -> str:
        self.now += timedelta(seconds=30)
        return self.code()


@pytest.fixture
def phone(monkeypatch: pytest.MonkeyPatch) -> Phone:
    phone = Phone()
    monkeypatch.setattr(second_factor, "utc_now", lambda: phone.now)
    return phone


def _switch_on(client: TestClient, phone: Phone) -> list[str]:
    answer = client.post(ON, json={"password": PASSWORD})
    assert answer.status_code == 200, answer.text
    phone.secret = answer.json()["secret"]
    answer = client.post(f"{ON}/confirm", json={"code": phone.next()})
    assert answer.status_code == 200, answer.text
    return answer.json()["codes"]


@pytest.fixture
def login(client: TestClient) -> Callable[..., tuple[int, Any]]:
    def attempt(user: User, code: str | None = None) -> tuple[int, Any]:
        client.cookies.clear()
        body = {"email": user.email, "password": PASSWORD, "code": code}
        answer = client.post("/api/login", json=body)
        return answer.status_code, answer.json().get("code")

    return attempt


@pytest.mark.parametrize(
    ("at", "code"),
    [
        (59, "287082"),
        (1111111109, "081804"),
        (1111111111, "050471"),
        (1234567890, "005924"),
        (2000000000, "279037"),
        (20000000000, "353130"),
    ],
)
def test_the_examples_of_the_standard(at: int, code: str) -> None:
    """RFC 6238, appendix B, the last six digits."""
    secret = base64.b32encode(b"12345678901234567890").decode()
    assert code_at(secret, at // 30) == code


def test_sign_in_with_a_code(
    client: TestClient, session: Session, sign_in: SignIn, phone: Phone, login: Any
) -> None:
    user = sign_in(Role.OPERATOR)
    other = dict(client.cookies)
    assert client.post("/api/login", json={"email": user.email, "password": PASSWORD}).is_success
    started = client.post(ON, json={"password": PASSWORD}).json()
    assert started["address"].startswith("otpauth://totp/gridowl%3Aoperator%40example.com?secret=")
    assert len(started["qr"]) == len(started["qr"][0]) >= 21
    assert login(user) == (200, None)  # not confirmed, so nothing has changed
    codes = _switch_on(client, phone)
    me = client.get("/api/me").json()
    assert (me["second_factor"], me["recovery_codes"], len(set(codes))) == (True, 10, 10)
    session.refresh(user)
    assert user.totp_secret
    assert phone.secret not in user.totp_secret
    client.cookies.clear()
    client.cookies.update(other)
    assert client.get("/api/me").status_code == 401  # the other browser

    assert login(user) == (401, "code_needed")
    assert login(user, phone.code()) == (422, "wrong_code")  # it was used to switch on
    assert login(user, phone.next()) == (200, None)
    assert login(user, phone.code()) == (422, "wrong_code")  # only once
    assert login(user, phone.code(2)) == (422, "wrong_code")
    assert login(user, phone.code(1)) == (200, None)  # a phone that is a little ahead
    assert login(user, codes[0].upper().replace("-", " ")) == (200, None)
    assert client.get("/api/me").json()["recovery_codes"] == 9
    assert login(user, codes[0]) == (422, "wrong_code")

    session.expire_all()
    ways = select(AuditLog.after).where(AuditLog.action == "login")
    assert [row["second_factor"] for row in session.scalars(ways) if row] == [
        "app",
        "app",
        "recovery_code",
    ]
    everything = str(session.scalars(select(AuditLog.after)).all())
    assert phone.secret not in everything
    assert session.scalars(select(AuditLog).where(AuditLog.action == "code_failed")).first()


def test_a_wrong_password_says_nothing_about_the_code(
    client: TestClient, sign_in: SignIn, phone: Phone
) -> None:
    user = sign_in()
    _switch_on(client, phone)
    body = {"email": user.email, "password": "wrong", "code": phone.next()}
    answer = client.post("/api/login", json=body)
    assert (answer.status_code, answer.json().get("code")) == (401, None)


def test_guessing_is_stopped(client: TestClient, sign_in: SignIn, phone: Phone, login: Any) -> None:
    user = sign_in()
    _switch_on(client, phone)
    for _ in range(10):
        assert login(user, "abc")[0] == 422
    assert login(user, phone.next())[0] == 429


def test_new_recovery_codes_and_off(
    client: TestClient, session: Session, sign_in: SignIn, phone: Phone, login: Any
) -> None:
    user = sign_in()
    assert client.post(f"{ON}/off", json={"code": "1"}).json()["code"] == "second_factor_off"
    assert client.post(f"{ON}/confirm", json={"code": "1"}).json()["code"] == "second_factor_off"
    refused = client.post(ON, json={"password": "wrong"}).json()
    assert (refused["code"], refused["field"]) == ("wrong_password", "password")
    old = _switch_on(client, phone)
    assert client.post(ON, json={"password": PASSWORD}).json()["code"] == "second_factor_on"
    new = client.post(f"{ON}/recovery-codes", json={"code": phone.next()}).json()["codes"]
    assert client.post(f"{ON}/off", json={"code": old[1]}).status_code == 422
    assert client.post(f"{ON}/off", json={"code": new[1]}).status_code == 204
    assert session.scalars(select(RecoveryCode)).all() == []
    assert login(user) == (200, None)


def test_an_organization_requires_it(
    client: TestClient, sign_in: SignIn, phone: Phone, login: Any
) -> None:
    viewer = sign_in(Role.VIEWER)
    admin = sign_in()
    rules = {"second_factor_required": True, "separate_approval": False}
    first = client.put("/api/organization-rules", json=rules).json()
    assert first["code"] == "second_factor_first"
    _switch_on(client, phone)
    assert client.put("/api/organization-rules", json=rules).json() == rules
    refused = client.post(f"{ON}/off", json={"code": phone.next()}).json()
    assert refused["code"] == "second_factor_required"

    assert login(viewer) == (200, None)
    assert client.get("/api/me").json()["second_factor_needed"] is True
    answer = client.get("/api/offers")
    assert (answer.status_code, answer.json()["code"]) == (403, "second_factor_needed")
    _switch_on(client, phone)
    assert client.get("/api/me").json()["second_factor_needed"] is False
    assert client.get("/api/meters").status_code == 200
    assert admin.id != viewer.id


def test_a_lost_phone(
    client: TestClient,
    session: Session,
    settings: Settings,
    sign_in: SignIn,
    phone: Phone,
    login: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    viewer = sign_in(Role.VIEWER)
    _switch_on(client, phone)
    admin = sign_in()
    path = "/api/users/{}/second-factor"
    assert client.delete(path.format(admin.id)).json()["code"] == "own_second_factor"
    assert client.delete(path.format(viewer.id)).status_code == 204
    assert client.delete(path.format(viewer.id)).json()["code"] == "second_factor_off"
    _switch_on(client, phone)
    assert login(viewer) == (200, None)

    monkeypatch.setattr(organizations, "get_settings", lambda: settings)
    monkeypatch.setattr("sys.argv", ["organizations", "second-factor-off", admin.email])
    assert organizations.main() == 0
    assert login(admin) == (200, None)
    assert organizations.main() == 1


def test_two_people_need_two_people(client: TestClient, sign_in: SignIn) -> None:
    sign_in(Role.VIEWER)
    sign_in()
    rules = {"second_factor_required": False, "separate_approval": True}
    assert client.put("/api/organization-rules", json=rules).json()["code"] == "one_person"
    sign_in(Role.OPERATOR)
    assert client.put("/api/organization-rules", json=rules).status_code == 403
