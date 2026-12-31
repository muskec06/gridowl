# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import date
from io import BytesIO
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.core import records
from gridowl.core.models import AuditLog, Organization, OrganizationKind, Role
from gridowl.metering import service
from gridowl.metering.models import Meter, Party, Plant, SettlementUnit, Site
from gridowl.settings import Settings
from sim.demo.seed import seed_master_data

METER = {"name": " Mall ", "external_id": "9001", "kind": "consumption", "source": "excel"}


def _post(client: TestClient, path: str, body: dict[str, Any]) -> dict[str, Any]:
    response = client.post(f"/api/{path}", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def test_meter_is_created_changed_and_audited(
    client: TestClient, session: Session, sign_in: SignIn
) -> None:
    sign_in(Role.OPERATOR)
    created = _post(client, "meters", METER)
    assert created["name"] == "Mall"
    assert created["multiplier"] == 1.0
    url = f"/api/meters/{created['id']}"
    changed = client.put(url, json=METER | {"name": "Mall 2", "serial": " "}).json()
    assert (changed["name"], changed["serial"]) == ("Mall 2", None)
    assert client.get(url).json() == changed
    rows = session.scalars(select(AuditLog).where(AuditLog.object_type == "meter")).all()
    assert [row.action for row in rows] == ["create", "update"]
    assert (rows[1].before, rows[1].after) == ({"name": "Mall"}, {"name": "Mall 2"})


def test_same_portal_id_twice_is_refused(client: TestClient, sign_in: SignIn) -> None:
    sign_in()
    _post(client, "meters", METER)
    response = client.post("/api/meters", json=METER)
    assert (response.status_code, response.json()["code"]) == (409, "duplicate")


def test_viewer_reads_but_does_not_write(client: TestClient, sign_in: SignIn) -> None:
    sign_in(Role.VIEWER)
    assert client.get("/api/meters").json() == []
    assert client.post("/api/meters", json=METER).status_code == 403


def test_other_organizations_records_do_not_exist(
    client: TestClient, session: Session, sign_in: SignIn
) -> None:
    other = Organization(name="Other", kind=OrganizationKind.SUPPLIER)
    session.add(other)
    session.flush()
    site = Site(organization_id=other.id, name="X", latitude=1, longitude=1)
    meter = Meter(
        organization_id=other.id, name="X", external_id="1", kind="consumption", source="excel"
    )
    session.add_all([site, meter])
    session.commit()
    sign_in()
    assert client.get("/api/meters").json() == []
    assert client.get(f"/api/meters/{meter.id}").status_code == 404
    assert client.put(f"/api/meters/{meter.id}", json=METER).status_code == 404
    response = client.post("/api/meters", json=METER | {"site_id": site.id})
    assert response.status_code == 422
    assert response.json()["field"] == "site_id"


def test_meter_and_unit_need_the_same_direction(client: TestClient, sign_in: SignIn) -> None:
    sign_in()
    party = _post(client, "parties", {"name": "Owner"})
    unit = _post(
        client,
        "settlement-units",
        {"name": "Unit", "direction": "generation", "party_id": party["id"]},
    )
    response = client.post("/api/meters", json=METER | {"settlement_unit_id": unit["id"]})
    assert response.json()["code"] == "direction_mismatch"


@pytest.mark.parametrize(
    ("license_type", "chosen", "expected"),
    [("licensed", None, True), ("unlicensed", None, False), ("unlicensed", True, True)],
)
def test_schedule_notification_default(
    client: TestClient, sign_in: SignIn, license_type: str, chosen: bool | None, expected: bool
) -> None:
    sign_in()
    body = {"name": "P", "technology": "solar", "license_type": license_type, "installed_mw": 1}
    plant = _post(client, "plants", body | {"schedule_notification": chosen})
    assert plant["schedule_notification"] is expected


def test_membership_periods(client: TestClient, session: Session, sign_in: SignIn) -> None:
    sign_in()
    owner = _post(client, "parties", {"name": "Owner"})
    aggregator = _post(client, "parties", {"name": "Aggregator"})
    unit = _post(
        client,
        "settlement-units",
        {"name": "Unit", "direction": "generation", "party_id": owner["id"]},
    )
    period = {"settlement_unit_id": unit["id"], "acting_party_id": aggregator["id"]}
    first = _post(
        client, "memberships", period | {"valid_from": "2026-01-01", "valid_to": "2026-06-30"}
    )

    def refused(**days: str) -> str:
        return client.post("/api/memberships", json=period | days).json()["code"]

    assert refused(valid_from="2026-06-30") == "period_overlap"
    assert refused(valid_from="2026-08-01", valid_to="2026-07-01") == "invalid_period"
    _post(client, "memberships", period | {"valid_from": "2026-08-01"})
    # editing a period does not collide with itself
    same = period | {"valid_from": "2026-01-01", "valid_to": "2026-07-15"}
    assert client.put(f"/api/memberships/{first['id']}", json=same).status_code == 200

    row = session.get(SettlementUnit, unit["id"])
    assert row is not None
    acting = [
        service.acting_party_id(session, row, day)
        for day in (date(2025, 12, 31), date(2026, 7, 15), date(2026, 7, 16), date(2027, 1, 1))
    ]
    assert acting == [owner["id"], aggregator["id"], owner["id"], aggregator["id"]]


def test_demo_master_data(session: Session, sign_in: SignIn, settings: Settings) -> None:
    user = sign_in()
    assert seed_master_data(session, user, settings)
    assert not seed_master_data(session, user, settings)
    assert len(records.list_own(session, Meter, user)) == 7
    assert len(records.list_own(session, Party, user)) == 3
    plants = records.list_own(session, Plant, user)
    assert [p.schedule_notification for p in plants] == [True, False]


def test_table_export_keeps_text_as_text(client: TestClient, sign_in: SignIn) -> None:
    sign_in(Role.VIEWER)
    body = {"title": "A/B", "columns": ["Name", "MWh"], "rows": [["=1+1", 2.5], ["Çağ"]]}
    response = client.post("/api/export/xlsx", json=body)
    sheet = load_workbook(BytesIO(response.content)).worksheets[0]
    assert sheet.title == "AB"
    assert [[c.value for c in row] for row in sheet.iter_rows()] == [
        ["Name", "MWh"],
        ["=1+1", 2.5],
        ["Çağ", None],
    ]
    assert sheet["A2"].data_type == "s"


def test_a_change_to_a_name_that_exists_is_refused(client: TestClient, sign_in: SignIn) -> None:
    """Also when a reference is looked up after the name was put in."""
    sign_in()
    party = _post(client, "parties", {"name": "P"})
    unit = {"name": "One", "direction": "consumption", "party_id": party["id"]}
    _post(client, "settlement-units", unit)
    second = _post(client, "settlement-units", unit | {"name": "Two"})
    response = client.put(f"/api/settlement-units/{second['id']}", json=unit)
    assert (response.status_code, response.json()["code"]) == (409, "duplicate")
