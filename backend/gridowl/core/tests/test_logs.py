# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""One line per request, and nothing in it that does not belong there."""

import io
import logging
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.core import logs


@pytest.fixture
def lines(monkeypatch: pytest.MonkeyPatch) -> Iterator[io.StringIO]:
    out = io.StringIO()
    monkeypatch.setattr("sys.stderr", out)
    root = logging.getLogger()
    before, level = root.handlers[:], root.level
    logs.configure()
    yield out
    root.handlers[:] = before
    root.setLevel(level)


def test_a_request_is_one_numbered_line(
    client: TestClient, sign_in: SignIn, lines: io.StringIO
) -> None:
    sign_in()
    lines.truncate(0)
    response = client.get("/api/jobs?search=Somebody")
    [line] = [row for row in lines.getvalue().splitlines() if "gridowl.request" in row]
    assert response.headers["x-request-id"] in line
    assert " GET /api/jobs 200 " in line
    assert "Somebody" not in line


def test_health_is_quiet(client: TestClient, lines: io.StringIO) -> None:
    client.get("/api/health")
    assert "gridowl.request" not in lines.getvalue()


def test_a_refused_sign_in_names_the_address_only(client: TestClient, lines: io.StringIO) -> None:
    client.post("/api/login", json={"email": "who@example.com", "password": "secret words"})
    text_ = lines.getvalue()
    assert "sign-in refused from testclient" in text_
    assert "who@example.com" not in text_
    assert "secret words" not in text_


def test_an_unexpected_error_has_a_code_and_hides_values(
    app: FastAPI, session: Session, lines: io.StringIO
) -> None:
    price = 1234 * 1000 + 567

    def broken() -> None:
        session.execute(text("select * from nowhere where price = :price"), {"price": price})

    app.router.routes.insert(0, app.router.route_class("/api/broken", broken))
    with TestClient(app) as client:
        response = client.get("/api/broken")
    assert response.status_code == 500
    assert response.json()["code"] == "internal"
    logged = lines.getvalue()
    assert response.headers["x-request-id"] in logged
    assert "nowhere" in logged
    assert "1234567" not in logged


def test_a_value_cannot_pretend_to_be_a_line(lines: io.StringIO) -> None:
    logging.getLogger("gridowl.x").warning("a\n2026-01-01T00:00:00Z info gridowl.x - b")
    assert len([row for row in lines.getvalue().splitlines() if row.startswith("2")]) == 1


def test_the_row_of_a_database_error_is_left_out(lines: io.StringIO) -> None:
    error = {"C": "23505", "D": "Key (name)=(O'Neill \\ Çağrı) already exists.", "F": "x.c"}
    logging.getLogger("gridowl.x").warning("%s", error)
    assert "Neill" not in lines.getvalue()
    assert "'F': 'x.c'" in lines.getvalue()
