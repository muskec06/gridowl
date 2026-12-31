# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Serves the built user interface; every non-API address answers with index.html."""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


def mount_frontend(app: FastAPI, directory: Path) -> None:
    index = directory / "index.html"
    if not index.is_file():
        return
    app.mount("/assets", StaticFiles(directory=directory / "assets", check_dir=False))
    top_level = {p.name for p in directory.iterdir() if p.is_file()}

    def page(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404)
        # only names that exist in the build are served, so no path can leave the directory
        if path in top_level and path != "index.html":
            # not every system knows the type of a web manifest
            kind = "application/manifest+json" if path.endswith(".webmanifest") else None
            return FileResponse(directory / path, media_type=kind)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    app.add_api_route("/{path:path}", page, include_in_schema=False)
