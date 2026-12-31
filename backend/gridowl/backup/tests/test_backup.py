# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""What does not need PostgreSQL: which files count, stay and are told about."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from gridowl.backup import keeper, service
from gridowl.backup.keeper import Keeper
from gridowl.conftest import SignIn
from gridowl.core.models import Organization, OrganizationKind, Role
from gridowl.core.time import utc_now
from gridowl.notify import events
from gridowl.notify import service as notify
from gridowl.notify.models import Kind
from gridowl.settings import Settings

NIGHT = datetime(2026, 3, 1, 23, 31, tzinfo=UTC)  # 02:31 local on March 2


@pytest.fixture
def place(settings: Settings, tmp_path: Path) -> Settings:
    folder = tmp_path / "backups"
    folder.mkdir()
    return settings.model_copy(update={"backup_dir": folder})


def _put(settings: Settings, at: datetime) -> None:
    assert settings.backup_dir
    (settings.backup_dir / at.strftime("gridowl-%Y%m%dT%H%M%SZ.backup")).write_bytes(b"x")


def test_only_finished_backups_are_listed(place: Settings) -> None:
    assert place.backup_dir
    _put(place, NIGHT)
    _put(place, NIGHT + timedelta(days=1))
    for name in (".gridowl-20260305T000000Z.backup.part", "notes.txt"):
        (place.backup_dir / name).write_text("")
    assert [row.at for row in service.listed(place)] == [NIGHT + timedelta(days=1), NIGHT]


def test_a_backup_is_due_from_half_past_two(place: Settings) -> None:
    assert service.due(place, NIGHT)
    _put(place, NIGHT - timedelta(days=1))
    assert not service.due(place, NIGHT - timedelta(minutes=2))
    assert service.due(place, NIGHT)
    _put(place, NIGHT)
    assert not service.due(place, NIGHT + timedelta(hours=20))


def test_late_is_told_to_admins_of_the_installation_only(
    place: Settings, session: Session, sign_in: SignIn
) -> None:
    admin = sign_in(Role.ADMIN)
    sign_in(Role.VIEWER)
    _put(place, NIGHT)
    assert events.of_installation(session, place, NIGHT + timedelta(hours=29)) == []
    now = NIGHT + timedelta(hours=31)
    found = events.of_installation(session, place, now)
    assert [event.kind for event in found] == [Kind.BACKUP_LATE]
    assert notify.record(session, admin.organization_id, found, now, by_mail=False) == 1
    assert len(notify.recent(session, admin, now)) == 1


def test_development_needs_no_backups(settings: Settings) -> None:
    assert not service.late(settings, NIGHT)
    assert service.late(settings.model_copy(update={"environment": "production"}), NIGHT)


def test_days_weeks_and_months_are_kept() -> None:
    nights = [NIGHT - timedelta(days=n) for n in range(800)]
    kept = sorted(service.kept(nights), reverse=True)
    assert kept[:7] == nights[:7]
    assert len(kept) <= 7 + 5 + 12
    assert (kept[0] - kept[-1]).days >= 300
    # thinning out again deletes nothing more
    assert service.kept(kept) == set(kept)


def test_thinning_deletes_only_backups(place: Settings) -> None:
    assert place.backup_dir
    for n in range(20):
        _put(place, NIGHT - timedelta(days=n))
    (place.backup_dir / "keep.txt").write_text("")
    assert service.thin_out(place) > 0
    assert (place.backup_dir / "keep.txt").exists()
    assert service.listed(place)[0].at == NIGHT


def test_a_failure_is_tried_again_after_a_while(
    place: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = NIGHT
    tries: list[datetime] = []

    def create(settings: Settings, at: datetime) -> None:
        tries.append(at)
        if len(tries) == 1:
            raise OSError("no space")
        _put(settings, at)

    monkeypatch.setattr(keeper.service, "create", create)
    thread = Keeper(place, clock=lambda: now)
    thread.look()
    assert thread.failed_at == NIGHT
    now += timedelta(minutes=5)
    thread.look()
    assert len(tries) == 1
    now += timedelta(minutes=11)
    thread.look()
    assert len(tries) == 2
    assert thread.failed_at is None
    thread.look()
    assert len(tries) == 2


def test_who_may_see_backups(client: TestClient, session: Session, sign_in: SignIn) -> None:
    admin = sign_in(Role.ADMIN)
    assert client.get("/api/me").json()["host"] is True
    assert client.get("/api/backups").json() == {
        "on": False,
        "late": False,
        "busy": False,
        "failed_at": None,
        "backups": [],
    }
    assert client.post("/api/backups").json()["code"] == "no_backups"
    other = Organization(name="Other", kind=OrganizationKind.SUPPLIER)
    session.add(other)
    session.flush()
    admin.organization_id = other.id
    session.commit()
    assert client.get("/api/me").json()["host"] is False
    assert client.get("/api/backups").status_code == 403


def test_sqlite_is_refused(place: Settings) -> None:
    with pytest.raises(service.RefusedError):
        service.create(place, utc_now())
