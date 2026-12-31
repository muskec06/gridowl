# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from pathlib import Path

from fastapi.testclient import TestClient

from gridowl.app import create_app
from gridowl.settings import Settings


def test_frontend_is_served_for_every_page_address(tmp_path: Path, database_url: str) -> None:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>app</html>")
    (dist / "favicon.svg").write_text("<svg/>")
    (dist / "manifest.webmanifest").write_text("{}")
    (dist / "assets" / "a.js").write_text("1")
    (tmp_path / "secret.txt").write_text("secret")
    client = TestClient(create_app(Settings(database_url=database_url, frontend_dir=dist)))
    assert "app" in client.get("/meters/3").text
    assert client.get("/favicon.svg").text == "<svg/>"
    manifest = client.get("/manifest.webmanifest")
    assert manifest.headers["content-type"] == "application/manifest+json"
    assert client.get("/assets/a.js").text == "1"
    assert client.get("/api/unknown").status_code == 404
    assert "secret" not in client.get("/%2e%2e/secret.txt").text
