# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The way there and back on PostgreSQL. Runs where GRIDOWL_TEST_POSTGRES_URL is set (CI)."""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Connection, Table, select, text
from sqlalchemy.engine import make_url

from gridowl.backup import service
from gridowl.backup.vault import DamagedError
from gridowl.core.db import make_engine, make_session_factory
from gridowl.core.models import AuditLog, Organization, OrganizationKind
from gridowl.core.time import utc_now
from gridowl.migrate import upgrade
from gridowl.settings import Settings

URL = os.environ.get("GRIDOWL_TEST_POSTGRES_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="GRIDOWL_TEST_POSTGRES_URL not set")
# tests run in several processes
FROM, TO = f"backup_from_{os.getpid()}", f"backup_to_{os.getpid()}"
AWKWARD = 'Çağrı\tŞ\\N\nİkinci "satır"'


def _server(*commands: str) -> None:
    engine = make_engine(URL)
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        for command in commands:
            connection.execute(text(command))
    engine.dispose()


@pytest.fixture
def place(settings: Settings, tmp_path: Path) -> Iterator[Settings]:
    """Settings with a database of their own."""
    drop = [f"drop database if exists {name} with (force)" for name in (FROM, TO)]
    _server(*drop, f"create database {FROM}", f"create database {TO}")
    models = tmp_path / "models" / "7"
    models.mkdir(parents=True)
    (models / "level.txt").write_bytes(bytes(range(256)) * 5000)
    yield settings.model_copy(
        update={"database_url": _url(FROM), "backup_dir": tmp_path / "backups"}
    )
    _server(*drop)


def _url(name: str) -> str:
    return make_url(URL).set(database=name).render_as_string(hide_password=False)


def _fill(url: str) -> None:
    upgrade(url)
    engine = make_engine(url)
    with make_session_factory(engine)() as session:
        organization = Organization(name=AWKWARD, kind=OrganizationKind.SUPPLIER)
        session.add(organization)
        session.flush()
        for number in range(500):
            session.add(
                AuditLog(
                    organization_id=organization.id,
                    action="test",
                    object_type="row",
                    object_id=str(number),
                    after={"text": AWKWARD, "none": None, "number": number / 7},
                )
            )
        session.commit()
    engine.dispose()


def _rows(url: str) -> list[tuple[object, ...]]:
    engine = make_engine(url)
    with engine.connect() as connection:
        rows = [tuple(row) for row in connection.execute(select(AuditLog.__table__))]
        rows += [tuple(row) for row in connection.execute(select(Organization.__table__))]
    engine.dispose()
    return rows


def test_there_and_back(place: Settings, tmp_path: Path) -> None:
    _fill(place.database_url)
    made = service.create(place, utc_now())
    assert made.path.stat().st_mode & 0o077 == 0
    assert AWKWARD.encode() not in made.path.read_bytes()
    assert [row.path for row in service.listed(place)] == [made.path]
    assert len(list(made.path.parent.iterdir())) == 1  # nothing is left beside it

    new = place.model_copy(update={"database_url": _url(TO), "model_dir": tmp_path / "back"})
    content = service.restore(new, made.path)
    assert content.rows == 501
    assert _rows(new.database_url) == _rows(place.database_url)
    model = "7/level.txt"
    assert (new.model_dir / model).read_bytes() == (place.model_dir / model).read_bytes()

    # life goes on: new rows get new numbers
    engine = make_engine(new.database_url)
    with make_session_factory(engine)() as session:
        session.add(Organization(name="Next", kind=OrganizationKind.SUPPLIER))
        session.commit()
    engine.dispose()
    # and what is there is never overwritten
    with pytest.raises(service.RefusedError, match="not empty"):
        service.restore(new, made.path)
    assert len(_rows(new.database_url)) == 502


def test_a_damaged_backup_changes_nothing(place: Settings) -> None:
    _fill(place.database_url)
    made = service.create(place, utc_now())
    data = bytearray(made.path.read_bytes())
    data[len(data) // 2] ^= 1
    made.path.write_bytes(data)
    new = place.model_copy(update={"database_url": _url(TO)})
    with pytest.raises(DamagedError):
        service.restore(new, made.path)
    engine = make_engine(new.database_url)
    with engine.connect() as connection:
        found = connection.scalar(text("select count(*) from pg_tables where schemaname='public'"))
    engine.dispose()
    assert found == 0


def test_rows_that_come_while_it_runs_are_not_half_in_it(
    place: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fill(place.database_url)
    tables = service._tables  # pyright: ignore[reportPrivateUsage]

    def slow(connection: Connection) -> list[Table]:
        found = tables(connection)
        engine = make_engine(_url(FROM))
        with engine.begin() as other:
            other.execute(text("delete from audit_log"))
        engine.dispose()
        return found

    monkeypatch.setattr(service, "_tables", slow)
    made = service.create(place, utc_now())
    assert service.check(place, made.path).tables["audit_log"][1] == 500
