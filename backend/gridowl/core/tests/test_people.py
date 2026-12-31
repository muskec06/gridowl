# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl import organizations
from gridowl.conftest import PASSWORD, SignIn
from gridowl.core import people
from gridowl.core.models import AuditLog, Invitation, Organization, OrganizationKind, Role, User
from gridowl.core.time import utc_now
from gridowl.settings import Settings

NEW = {"email": " New@Example.com ", "name": "New person", "role": "operator"}
CHOSEN = "a password of my own"


def _login(client: TestClient, email: str, password: str) -> int:
    return client.post("/api/login", json={"email": email, "password": password}).status_code


def test_an_invited_person_chooses_a_password(
    client: TestClient, session: Session, sign_in: SignIn
) -> None:
    sign_in()
    token = client.post("/api/users", json=NEW).json()["token"]
    [person] = [row for row in client.get("/api/users").json() if row["name"] == "New person"]
    assert (person["email"], person["invited"]) == ("new@example.com", True)
    assert client.post("/api/users", json=NEW).json()["code"] == "email_taken"
    # nothing is stored with which the link could be made again
    assert token not in session.scalars(select(Invitation.token_hash)).all()
    assert _login(client, "new@example.com", "") == 401

    short = client.post("/api/welcome", json={"token": token, "password": "short"}).json()
    assert short["code"] == "password_short"
    body = {"token": token, "password": CHOSEN}
    assert client.post("/api/welcome", json=body).json() == {"email": "new@example.com"}
    assert client.post("/api/welcome", json=body).json()["code"] == "link_ended"  # only once
    assert _login(client, "new@example.com", CHOSEN) == 200
    assert client.get("/api/users").status_code == 403  # an operator
    log = select(AuditLog.after).where(AuditLog.object_type == "user_account")
    assert CHOSEN not in str(session.scalars(log).all())
    assert "example" not in str(session.scalars(log).all())


def test_links_end(client: TestClient, session: Session, sign_in: SignIn) -> None:
    admin = sign_in()
    person, first = people.add_person(session, admin, "a@example.com", "A", Role.VIEWER)
    second = client.post(f"/api/users/{person.id}/invitation").json()["token"]
    now = utc_now()

    def code(token: str) -> str:
        answer = client.post("/api/welcome", json={"token": token, "password": CHOSEN})
        return answer.json().get("code", "ok")

    assert code(first) == "link_ended"  # replaced by the second
    session.scalars(select(Invitation)).one().expires_at = now - timedelta(seconds=1)
    session.commit()
    assert code(second) == "link_ended"
    third = people.invite_again(session, admin, person.id)
    off = {"name": "A", "role": "viewer", "active": False}
    assert client.put(f"/api/users/{person.id}", json=off).json()["active"] is False
    assert code(third) == "link_ended"
    refused = client.post(f"/api/users/{person.id}/invitation").json()
    assert refused["code"] == "person_inactive"


def test_a_removed_person_is_signed_out_at_once(
    client: TestClient, session: Session, sign_in: SignIn
) -> None:
    viewer = sign_in(Role.VIEWER)
    cookies = dict(client.cookies)
    admin = sign_in()
    changed = {"name": "Renamed", "role": "viewer", "active": False}
    assert client.put(f"/api/users/{viewer.id}", json=changed).status_code == 200
    own = {"name": "Me", "role": "viewer", "active": True}
    assert client.put(f"/api/users/{admin.id}", json=own).json()["code"] == "own_account"
    client.cookies.clear()
    client.cookies.update(cookies)
    assert client.get("/api/me").status_code == 401
    assert _login(client, viewer.email, PASSWORD) == 401


def test_the_command(
    session: Session,
    organization: Organization,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(organizations, "get_settings", lambda: settings)

    def run(*arguments: str) -> tuple[int, str]:
        monkeypatch.setattr("sys.argv", ["organizations", *arguments])
        code = organizations.main()
        said = capsys.readouterr()
        return code, said.out + said.err

    code, said = run("create", "Second Supply", "--email", "first@example.com")
    assert code == 0
    token = said.strip().rsplit("#", 1)[1]
    assert people.choose_password(session, token, CHOSEN, utc_now()).role is Role.ADMIN
    token = run("link", "First@example.com")[1].strip().rsplit("#", 1)[1]
    assert people.choose_password(session, token, CHOSEN, utc_now()).email == "first@example.com"
    assert run("link", "nobody@example.com")[0] == 1
    assert run("create", "Second Supply", "--email", "x@example.com")[0] == 1
    assert run("create", "Third Supply", "--email", "first@example.com")[0] == 1
    assert "Third" not in run("list")[1]  # not half created
    new = session.scalars(select(Organization).where(Organization.name == "Second Supply")).one()
    assert new.kind is OrganizationKind.SUPPLIER
    assert run("off", str(new.id))[0] == 0
    assert "off  Second Supply  (1 people)" in run("list")[1]
    assert "stays on" in run("off", str(organization.id))[1]
    assert run("on", str(new.id))[0] == 0


def test_nobody_signs_in_to_an_organization_that_is_off(
    client: TestClient, session: Session, sign_in: SignIn
) -> None:
    sign_in()
    second, token = people.create_organization(
        session, "Second Supply", OrganizationKind.SUPPLIER, "first@example.com", "First"
    )
    people.choose_password(session, token, CHOSEN, utc_now())
    assert _login(client, "first@example.com", CHOSEN) == 200
    people.set_active(session, second.id, False)
    assert client.get("/api/me").status_code == 401
    assert _login(client, "first@example.com", CHOSEN) == 401
    assert session.scalars(select(User).where(User.email == "first@example.com")).one().active
