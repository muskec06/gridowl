# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.connectors.tests.test_meter_layout import workbook
from gridowl.core.models import AuditLog, Role
from gridowl.core.time import day_start
from gridowl.metering import readings
from gridowl.metering.imports import import_workbooks
from gridowl.metering.models import Meter
from gridowl.metering.readings import Step
from gridowl.settings import Settings
from sim.demo import consumption, excel
from sim.demo.seed import seed_master_data

NOW = datetime(2025, 5, 10, 6, tzinfo=UTC)


def _files(folder: Path, now: datetime, language: str = "en") -> list[tuple[str, bytes]]:
    paths = [
        excel.write_month(folder, meter.meter_id, 2025, 5, now, language)
        for meter in consumption.METERS
    ]
    return [(path.name, path.read_bytes()) for path in paths]


def test_preview_confirm_and_repeat(
    session: Session, sign_in: SignIn, settings: Settings, tmp_path: Path
) -> None:
    user = sign_in()
    seed_master_data(session, user, settings)
    files = _files(tmp_path, NOW, "tr")
    preview = import_workbooks(session, files, user, NOW, confirm=False)
    assert [r.problem for r in preview] == [None] * 5
    assert all(r.new + r.not_arrived == 31 * 24 and r.new > 100 for r in preview)
    [day] = readings.total(session, [1, 2, 3, 4, 5], date(2025, 5, 2), date(2025, 5, 2), Step.DAY)
    assert day.present == 0  # a preview stores nothing

    stored = import_workbooks(session, files, user, NOW, confirm=True)
    assert [r.new for r in stored] == [r.new for r in preview]
    again = import_workbooks(session, files, user, NOW, confirm=True)
    assert [(r.new, r.changed) for r in again] == [(0, 0)] * 5

    meters = {m.external_id: m for m in session.scalars(select(Meter))}
    for demo in consumption.METERS:
        meter = meters[demo.meter_id]
        got = readings.values(session, meter.id, day_start(date(2025, 5, 1)), NOW)
        got = [v for v in got if v.quality.is_real]
        expected = consumption.arrived(demo.meter_id, day_start(date(2025, 5, 1)), NOW, NOW)
        assert [v.hour for v in got] == [t.to_pydatetime() for t in expected.index]
        assert [v.consumption_mwh for v in got] == pytest.approx(
            (expected["consumption_kwh"] / 1000).tolist()
        )
    imports = session.scalars(select(AuditLog).where(AuditLog.action == "import")).all()
    assert len(imports) == 2


def test_a_later_file_brings_the_late_hours(
    session: Session, sign_in: SignIn, settings: Settings, tmp_path: Path
) -> None:
    user = sign_in()
    seed_master_data(session, user, settings)
    first = import_workbooks(session, _files(tmp_path, NOW), user, NOW, confirm=True)
    later = datetime(2025, 5, 14, 6, tzinfo=UTC)
    second = import_workbooks(session, _files(tmp_path, later), user, later, confirm=True)
    assert all(b.new >= 90 and b.unchanged == a.new for a, b in zip(first, second, strict=True))


def test_problems_do_not_stop_the_other_files(
    client: TestClient, session: Session, sign_in: SignIn, settings: Settings, tmp_path: Path
) -> None:
    user = sign_in(Role.OPERATOR)
    seed_master_data(session, user, settings)
    good = _files(tmp_path, NOW)[0]
    uploads = [
        good,
        good,
        ("notes.xlsx", b"x"),
        ("OSF_May_2025_555.xlsx", good[1]),
        ("OSF_June_2025_90000001.xlsx", b"x"),
    ]
    answer = client.post(
        "/api/imports/meter-excel?confirm=true", files=[("files", f) for f in uploads]
    ).json()
    assert answer["stored"]
    assert [f["problem"] for f in answer["files"]] == [
        None,
        "repeated_file",
        "not_a_workbook",
        "unknown_meter",
        "not_a_workbook",
    ]
    assert answer["files"][0]["new"] > 0


def test_viewer_cannot_import(client: TestClient, sign_in: SignIn) -> None:
    sign_in(Role.VIEWER)
    response = client.post("/api/imports/meter-excel", files=[("files", ("a.xlsx", b""))])
    assert response.status_code == 403


HEADER = ["Tarih", "Tüketim (kWh)"]
SPEC: dict[str, Any] = {
    "header_row": 1,
    "time": {"index": 0, "name": "Tarih"},
    "consumption": {"index": 1, "name": "Tüketim (kWh)"},
    "meter_from": "file_name",
    "unit": "kWh",
    "minutes": 60,
    "clock": "start",
}


def _portal_file(name: str, *values: float | None, day: int = 2) -> tuple[str, bytes]:
    rows = [[f"{day:02d}.05.2025 {hour:02d}:00", v] for hour, v in enumerate(values)]
    return name, workbook(HEADER, *rows)


def _send(client: TestClient, *files: tuple[str, bytes], confirm: bool = False, **form: Any) -> Any:
    answer = client.post(
        f"/api/imports/meter-excel?confirm={confirm}",
        files=[("files", file) for file in files],
        data={name: json.dumps(value) for name, value in form.items()},
    )
    assert answer.status_code == 200, answer.text
    return answer.json()["files"]


def test_a_described_layout(
    client: TestClient, session: Session, sign_in: SignIn, settings: Settings
) -> None:
    user = sign_in(Role.OPERATOR)
    seed_master_data(session, user, settings)
    number = consumption.METERS[0].meter_id
    file = _portal_file(f"rapor {number} mayis.xlsx", 10, 0, None, 30)
    assert _send(client, file)[0]["problem"] == "unknown_layout"
    seen = client.post("/api/imports/inspect", files={"file": file}).json()
    assert seen["sheets"]["Sayfa1"][1] == ["02.05.2025 00:00", "10"]
    assert (seen["draft"]["time"], seen["draft"]["consumption"]) == (0, 1)
    [tried] = _send(client, file, layout=SPEC)
    assert (tried["problem"], tried["new"], tried["incomplete"]) == (None, 3, 1)
    refused = client.post(
        "/api/imports/meter-excel?confirm=true",
        files=[("files", file)],
        data={"layout": json.dumps(SPEC)},
    )
    assert refused.json()["code"] == "layout_not_saved"

    body = {"name": "Portal A", "spec": SPEC}
    created = client.post("/api/import-layouts", json=body)
    assert created.status_code == 201, created.text
    [stored] = _send(client, file, confirm=True)
    assert (stored["layout"], stored["external_id"], stored["new"]) == ("Portal A", number, 3)
    assert (stored["first"], stored["last"], stored["total_mwh"]) == (
        "2025-05-02",
        "2025-05-02",
        pytest.approx(0.04),
    )
    start = day_start(date(2025, 5, 2))
    rows = readings.values(session, stored["meter_id"], start, start + timedelta(hours=4))
    real = {(v.hour - start) // timedelta(hours=1) for v in rows if v.quality.is_real}
    assert real == {0, 1, 3}  # a written 0 is a reading, an empty cell is none
    copy = (f"kopya {number}.xlsx", file[1])
    assert [f["problem"] for f in _send(client, file, copy)] == [None, "repeated_file"]

    [layout] = client.get("/api/import-layouts").json()
    assert client.delete(f"/api/import-layouts/{layout['id']}").status_code == 204
    assert _send(client, file)[0]["problem"] == "unknown_layout"


def test_a_person_says_which_meter(
    client: TestClient, session: Session, sign_in: SignIn, settings: Settings
) -> None:
    user = sign_in(Role.OPERATOR)
    seed_master_data(session, user, settings)
    spec = SPEC | {"meter_from": "choice"}
    assert client.post("/api/import-layouts", json={"name": "B", "spec": spec}).status_code == 201
    file = _portal_file("rapor.xlsx", 1, 2)
    assert _send(client, file)[0]["problem"] == "choose_meter"
    meter = session.scalars(select(Meter)).first()
    assert meter
    assert _send(client, file, meters={"rapor.xlsx": meter.id})[0]["meter_id"] == meter.id
    assert _send(client, file, meters={"rapor.xlsx": 9999})[0]["problem"] == "choose_meter"


def test_a_layout_that_says_too_little(client: TestClient, sign_in: SignIn) -> None:
    sign_in(Role.OPERATOR)
    for change in ({"consumption": None}, {"meter_from": "column"}, {"clock": "number"}):
        body = {"name": "X", "spec": SPEC | change}
        assert client.post("/api/import-layouts", json=body).status_code == 422, change
