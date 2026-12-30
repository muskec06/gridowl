# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Shared fixtures: every test gets its own migrated SQLite database."""

import shutil
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from argon2 import PasswordHasher
from cryptography.fernet import Fernet
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from gridowl.app import create_app
from gridowl.connectors.cas import TicketStore
from gridowl.core.db import make_engine, make_session_factory
from gridowl.core.models import Organization, OrganizationKind, Role, User
from gridowl.migrate import upgrade
from gridowl.settings import Settings
from sim.app import create_app as create_simulator


@pytest.fixture(scope="session")
def migrated_file(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Migrations run once; tests copy the resulting file."""
    path = tmp_path_factory.mktemp("db") / "template.db"
    upgrade(f"sqlite:///{path}")
    return path


@pytest.fixture
def database_url(migrated_file: Path, tmp_path: Path) -> str:
    path = tmp_path / "test.db"
    shutil.copy(migrated_file, path)
    return f"sqlite:///{path}"


@pytest.fixture
def engine(database_url: str) -> Iterator[Engine]:
    engine = make_engine(database_url)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with make_session_factory(engine)() as session:
        yield session


@pytest.fixture
def settings(database_url: str, tmp_path: Path) -> Settings:
    return Settings(
        database_url=database_url,
        frontend_dir=Path("/nonexistent"),
        secret_key=Fernet.generate_key().decode(),
        connector_hosts=["sim"],
        weather_forecast_url="http://sim/weather/v1/forecast",
        weather_archive_url="http://sim/weather/v1/archive",
        transparency_url="http://sim/transparency/electricity-service",
        transparency_ticket_url="http://sim/cas/v1/tickets",
        cas_url="http://sim/cas/v1/tickets",
        scheduler_enabled=False,
        model_dir=tmp_path / "models",
    )


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    return create_app(settings)


class SimClock:
    """Time inside the simulators; tests move it."""

    def __init__(self) -> None:
        self.now = datetime(2026, 4, 10, 6, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def sim_clock() -> SimClock:
    return SimClock()


@pytest.fixture
def sim_http(sim_clock: SimClock, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """The simulators in memory; every connector of the test talks to it."""
    client = TestClient(create_simulator(sim_clock), base_url="http://sim")
    monkeypatch.setenv("SIM_MAIL_PORT", "0")  # any free port: tests run side by side
    monkeypatch.setattr("gridowl.connectors.service.make_http", lambda: client)
    monkeypatch.setattr("gridowl.connectors.service._tickets", TicketStore())
    return client


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as client:
        yield client


PASSWORD = "correct horse battery"


@pytest.fixture(scope="session")
def password_hash() -> str:
    """A cheap hash: the real one is slow on purpose, and every signed-in test verifies it."""
    return PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash(PASSWORD)


@pytest.fixture
def organization(session: Session) -> Organization:
    row = Organization(name="Demo Supply", kind=OrganizationKind.SUPPLIER)
    session.add(row)
    session.commit()
    return row


SignIn = Callable[..., User]


@pytest.fixture
def sign_in(
    client: TestClient, session: Session, organization: Organization, password_hash: str
) -> SignIn:
    """Create a user with a role and sign the test client in as that user."""

    def create(role: Role = Role.ADMIN, organization_id: int | None = None) -> User:
        user = User(
            organization_id=organization_id or organization.id,
            email=f"{role}@example.com",
            name=f"Demo {role}",
            password_hash=password_hash,
            role=role,
        )
        session.add(user)
        session.commit()
        response = client.post("/api/login", json={"email": user.email, "password": PASSWORD})
        assert response.status_code == 200
        return user

    return create
