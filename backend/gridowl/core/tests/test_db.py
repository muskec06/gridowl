# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
import os
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from gridowl.core.db import make_engine
from gridowl.core.models import AuditLog, Organization, OrganizationKind, Role, User
from gridowl.migrate import upgrade
from gridowl.models import Base

POSTGRES_URL = os.environ.get("GRIDOWL_TEST_POSTGRES_URL", "")


def _differences(engine: Engine) -> object:
    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        return compare_metadata(context, Base.metadata)


def test_migrations_match_models(engine: Engine) -> None:
    assert _differences(engine) == []


@pytest.mark.skipif(not POSTGRES_URL, reason="GRIDOWL_TEST_POSTGRES_URL not set")
def test_migrations_match_models_on_postgres() -> None:
    upgrade(POSTGRES_URL)
    engine = make_engine(POSTGRES_URL)
    assert _differences(engine) == []
    engine.dispose()


def test_a_table_with_rows_that_point_to_it_is_migrated(tmp_path: Path) -> None:
    """The change of 0020 makes connector_account anew, while meters belong to its rows."""
    url = f"sqlite:///{tmp_path / 'old.db'}"
    upgrade(url, "0019")
    engine = make_engine(url)
    now = "2026-01-01 00:00:00"
    stamps = {"created_at": now, "updated_at": now}
    owned = stamps | {"organization_id": 1}
    rows: list[tuple[str, dict[str, Any]]] = [
        ("organization", {"name": "Demo", "kind": "supplier", "active": 1} | stamps),
        ("party", {"name": "Demo"} | owned),
        ("settlement_unit", {"name": "A", "direction": "consumption", "party_id": 1} | owned),
        (
            "connector_account",
            {"name": "P", "kind": "aril", "base_url": "", "user_name": "", "secret": ""}
            | {"enabled": 1}
            | owned,
        ),
        (
            "meter",
            {"name": "M", "external_id": "1", "kind": "consumption", "source": "aril"}
            | {"multiplier": 1, "arrival_hours": 24, "active": 1}
            | {"settlement_unit_id": 1, "connector_account_id": 1}
            | owned,
        ),
    ]
    with engine.begin() as connection:
        for table, values in rows:
            names = ", ".join(values)
            marks = ", ".join(f":{name}" for name in values)
            connection.execute(text(f"INSERT INTO {table} ({names}) VALUES ({marks})"), values)
    engine.dispose()
    upgrade(url)
    engine = make_engine(url)
    with engine.connect() as connection:
        query = "SELECT a.name, a.mode FROM meter m JOIN connector_account a ON a.id = m."
        found = connection.execute(text(f"{query}connector_account_id")).all()
        assert [tuple(row) for row in found] == [("P", "prepare")]
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1
    engine.dispose()


def test_datetimes_come_back_as_utc(session: Session) -> None:
    local = datetime(2026, 1, 1, 3, tzinfo=timezone(timedelta(hours=3)))
    session.add(AuditLog(at=local, action="test", object_type="test", after={"a": 1}))
    session.commit()
    session.expire_all()
    row = session.scalars(select(AuditLog)).one()
    assert row.at == datetime(2026, 1, 1, tzinfo=UTC)
    assert row.at.tzinfo is UTC
    assert row.after == {"a": 1}


def test_record_columns_are_filled(session: Session) -> None:
    organization = Organization(name="Demo", kind=OrganizationKind.SUPPLIER)
    session.add(organization)
    session.commit()
    assert organization.active
    assert organization.created_at.tzinfo is UTC


def test_foreign_keys_are_enforced(session: Session) -> None:
    session.add(
        User(
            organization_id=99, email="a@example.com", name="", password_hash="x", role=Role.VIEWER
        )
    )
    with pytest.raises(IntegrityError):
        session.commit()
