# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.core.models import AuditLog, Organization, OrganizationKind, Role
from gridowl.forecast.calendar import day_types
from gridowl.forecast.models import DayType


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2026, 3, 19), DayType.EVE),
        (date(2026, 3, 20), DayType.FIRST_DAY),
        (date(2026, 3, 22), DayType.RELIGIOUS),
        (date(2026, 3, 23), DayType.NORMAL),
        (date(2026, 1, 1), DayType.NEW_YEAR),
        (date(2026, 1, 2), DayType.BRIDGE),  # Friday after New Year's Thursday
        (date(2026, 5, 18), DayType.BRIDGE),  # Monday before Tuesday 19 May
        (date(2026, 7, 16), DayType.NORMAL),  # Thursday after a Wednesday holiday
        (date(2023, 4, 23), DayType.RELIGIOUS),  # third day of the holiday, and 23 April
        (date(2026, 8, 31), DayType.NORMAL),  # Monday after a Sunday holiday
    ],
)
def test_types(session: Session, organization: Organization, day: date, expected: DayType) -> None:
    assert day_types(session, organization.id, day, day) == {day: expected}
    # the same answer inside a longer range
    year = day_types(session, organization.id, date(day.year, 1, 1), date(day.year, 12, 31))
    assert year[day] is expected
    assert len(year) == 365


def test_changes_belong_to_one_organization(
    client: TestClient, session: Session, sign_in: SignIn
) -> None:
    user = sign_in(Role.OPERATOR)
    other = Organization(name="Other", kind=OrganizationKind.SUPPLIER)
    session.add(other)
    session.commit()
    thursday = date(2026, 10, 1)
    body = {"type": "fixed", "name": " Local day "}
    assert client.put(f"/api/holidays/{thursday}", json=body).status_code == 204

    def types(organization_id: int) -> list[DayType]:
        return list(day_types(session, organization_id, thursday, date(2026, 10, 2)).values())

    assert types(user.organization_id) == [DayType.FIXED, DayType.BRIDGE]
    assert types(other.id) == [DayType.NORMAL, DayType.NORMAL]
    listed = client.get("/api/holidays?year=2026").json()
    assert listed["complete"]
    assert {
        "day": "2026-10-01",
        "type": "fixed",
        "code": None,
        "name": "Local day",
        "changed": True,
    } in listed["days"]
    assert not client.get("/api/holidays?year=2028").json()["complete"]

    # a holiday can be taken away, and everything can be put back
    client.put("/api/holidays/2026-10-29", json={"type": "normal"})
    assert day_types(session, user.organization_id, date(2026, 10, 29), date(2026, 10, 29)) == {
        date(2026, 10, 29): DayType.NORMAL
    }
    for day in ("2026-10-01", "2026-10-29"):
        assert client.delete(f"/api/holidays/{day}").status_code == 204
    assert types(user.organization_id) == [DayType.NORMAL, DayType.NORMAL]
    actions = session.scalars(select(AuditLog.action).where(AuditLog.object_type == "holiday"))
    assert sorted(actions) == ["restore", "restore", "update", "update"]


def test_viewer_cannot_change(client: TestClient, sign_in: SignIn) -> None:
    sign_in(Role.VIEWER)
    assert client.put("/api/holidays/2026-10-01", json={"type": "fixed"}).status_code == 403
    assert client.delete("/api/holidays/2026-10-01").status_code == 403
