# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Shared fixtures: every test gets its own migrated SQLite database."""

import shutil
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from gridowl.app import create_app
from gridowl.core.auth import hash_password
from gridowl.core.db import make_engine, make_session_factory
from gridowl.core.models import Organization, OrganizationKind, Role, User
from gridowl.migrate import upgrade
from gridowl.settings import Settings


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
def app(database_url: str) -> FastAPI:
    return create_app(Settings(database_url=database_url, frontend_dir=Path("/nonexistent")))


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as client:
        yield client


PASSWORD = "correct horse battery"


@pytest.fixture(scope="session")
def password_hash() -> str:
    """Hashing is slow on purpose; tests share one hash."""
    return hash_password(PASSWORD)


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
