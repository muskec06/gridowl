# Third-party licenses

gridowl itself is proprietary (LICENSE). Dependencies must be permissively
licensed: MIT, BSD, Apache-2.0, PSF, ISC, MPL-2.0 (unmodified). GPL, AGPL and
LGPL code is not imported, linked or copied (D-002).

| Component | License | Used for |
| --- | --- | --- |
| FastAPI, pydantic, pydantic-settings | MIT | HTTP API, validation, settings |
| Starlette, Uvicorn | BSD-3-Clause | ASGI framework and server |
| pytest, ruff, pyright | MIT | tests, lint, types (development only) |
| httpx2 (with httpcore2, truststore) | BSD-3-Clause, MIT | HTTP client; API tests |
| hatchling, uv | MIT, Apache-2.0/MIT | build, environment (development only) |
| SQLAlchemy, Alembic, Mako | MIT | database access and migrations |
| pg8000 (with scramp, asn1crypto) | BSD-3-Clause, MIT | PostgreSQL driver |
| python-dateutil, tzdata | Apache-2.0/BSD, Apache-2.0 | dates (transitive) |
| anyio, h11, idna, click, MarkupSafe and other transitive packages | MIT, BSD-3-Clause | runtime support |
