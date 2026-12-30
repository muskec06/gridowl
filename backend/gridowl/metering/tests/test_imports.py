# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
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
        "file_name",
        "unknown_meter",
        "not_a_workbook",
    ]
    assert answer["files"][0]["new"] > 0


def test_viewer_cannot_import(client: TestClient, sign_in: SignIn) -> None:
    sign_in(Role.VIEWER)
    response = client.post("/api/imports/meter-excel", files=[("files", ("a.xlsx", b""))])
    assert response.status_code == 403
