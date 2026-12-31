# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from gridowl import __version__
from gridowl.core import heartbeat
from gridowl.core.db import make_engine, make_session_factory
from gridowl.core.heartbeat import Heartbeat


def test_health_reports_status_and_version(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "version": __version__,
        "parts": {"database": True},
    }


def test_a_database_that_is_away_is_told(client: TestClient, tmp_path: Path) -> None:
    client.app.state.session_factory = make_session_factory(  # pyright: ignore
        make_engine(f"sqlite:///file:{tmp_path}/none.db?mode=ro&uri=true")
    )
    response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json()["status"] == "down"


def test_a_scheduler_that_stopped_is_told(client: TestClient) -> None:
    alive, stopped = Heartbeat(60), Heartbeat(60)
    alive.beat()
    client.app.state.workers = {  # pyright: ignore
        "jobs": SimpleNamespace(heart=stopped),
        "notifications": SimpleNamespace(heart=alive),
    }
    response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json()["parts"] == {"database": True, "jobs": False, "notifications": True}


def test_a_heart_stops_after_its_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 100.0
    monkeypatch.setattr(heartbeat.time, "monotonic", lambda: now)
    heart = Heartbeat(60)
    assert not heart.alive()
    heart.beat()
    now = 159
    assert heart.alive()
    now = 160
    assert not heart.alive()
