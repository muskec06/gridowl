# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
import csv
import hashlib
import io
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.core.models import AuditLog, Role, User
from gridowl.core.time import market_day_period, utc_now
from gridowl.metering.models import Direction, Plant, SettlementUnit
from gridowl.settings import Settings
from sim.demo.seed import seed_master_data

LOTS = [0, *range(101, 124)]


@pytest.fixture
def day() -> date:
    return market_day_period(utc_now())[0] + timedelta(days=1)


@pytest.fixture
def unit(session: Session, sign_in: SignIn, settings: Settings) -> SettlementUnit:
    user: User = sign_in(Role.OPERATOR)
    seed_master_data(session, user, settings)
    query = select(SettlementUnit).where(SettlementUnit.name == "Demo Portfolio")
    unit = session.scalars(query).one()
    unit.name, unit.code = "Işık Ünitesi / 1", "TEST-UNIT-1"
    session.commit()
    return unit


def _offer(client: TestClient, unit: SettlementUnit, day: date, approve: bool = True) -> str:
    body = {"settlement_unit_id": unit.id, "day": str(day), "source": "manual", "lots": LOTS}
    url = f"/api/offers/{client.post('/api/offers', json=body).json()['id']}"
    client.put(url, json={"lots": LOTS, "min_price": 0, "max_price": 1234.56})
    if approve:
        assert client.post(f"{url}/approve").status_code == 200
    return url


def _sheet(content: bytes) -> list[tuple[Any, ...]]:
    sheet = load_workbook(io.BytesIO(content)).worksheets[0]
    return list(sheet.iter_rows(min_row=2, values_only=True))


def _csv(content: bytes) -> list[list[str]]:
    return list(csv.reader(io.StringIO(content.decode("utf-8-sig")), delimiter=";"))


def test_files_read_back_equal_the_offer(
    client: TestClient, session: Session, unit: SettlementUnit, day: date
) -> None:
    url = _offer(client, unit, day)
    excel = client.post(f"{url}/files/hourly_offer")
    name = f"GOP_{day}_Isik-Unitesi-1_v1.xlsx"
    assert excel.headers["content-disposition"] == f'attachment; filename="{name}"'
    rows = _sheet(excel.content)
    assert [row[1] for row in rows][::23] == ["00:00-01:00", "23:00-24:00"]
    assert {row[0] for row in rows} == {str(day)}
    assert [(row[2], row[4]) for row in rows] == [(0, 1234.56)] * 24
    assert [row[3] for row in rows] == [row[5] for row in rows] == LOTS

    schedule = client.post(f"{url}/files/schedule")
    [header, *hours] = _csv(schedule.content)
    assert header == ["Tarih", "Saat", "UEVÇB EIC", "KGÜP (MW)"]
    assert hours[1] == [f"{day:%d.%m.%Y}", "01:00-02:00", "TEST-UNIT-1", "-10,1"]
    assert hours[0][3] == "0,0"
    assert [round(-10 * float(row[3].replace(",", "."))) for row in hours] == LOTS

    # who, when, version and hash of both files
    log = session.scalars(select(AuditLog).where(AuditLog.action == "export")).all()
    for row, answer in zip(log, (excel, schedule), strict=True):
        assert row.user_id is not None
        assert row.after is not None
        assert row.after["version"] == 1
        assert row.after["sha256"] == hashlib.sha256(answer.content).hexdigest()
    [offer] = client.get(
        "/api/offers", params={"settlement_unit_id": unit.id, "day": str(day)}
    ).json()
    assert [(e["kind"], e["by"]) for e in offer["exports"]] == [
        ("schedule", "Demo operator"),
        ("hourly_offer", "Demo operator"),
    ]


def test_a_plant_sells(
    client: TestClient, session: Session, unit: SettlementUnit, day: date
) -> None:
    unit.direction = Direction.GENERATION
    session.commit()
    url = _offer(client, unit, day)
    assert [row[3] for row in _sheet(client.post(f"{url}/files/hourly_offer").content)][1] == -101
    assert client.post(f"{url}/files/schedule").json()["code"] == "no_schedule"
    plant = session.scalars(select(Plant).where(Plant.schedule_notification)).first()
    assert plant is not None
    plant.settlement_unit_id = unit.id
    session.commit()
    assert _csv(client.post(f"{url}/files/schedule").content)[2][3] == "10,1"


def test_only_the_approved_version(
    client: TestClient, session: Session, unit: SettlementUnit, day: date, sign_in: SignIn
) -> None:
    def refused(url: str, kind: str = "hourly_offer") -> tuple[int, str]:
        answer = client.post(f"{url}/files/{kind}")
        return answer.status_code, answer.json().get("code", "")

    first = _offer(client, unit, day)
    second = _offer(client, unit, day, approve=False)
    assert refused(second) == (409, "not_approved")
    client.post(f"{second}/approve")
    assert refused(first) == (409, "not_approved")
    assert refused(second, "other")[0] == 422
    unit.code = None
    session.commit()
    assert refused(second, "schedule") == (409, "unit_code_missing")
    assert session.scalars(select(AuditLog).where(AuditLog.action == "export")).all() == []
    sign_in(Role.VIEWER)
    assert refused(second)[0] == 403
