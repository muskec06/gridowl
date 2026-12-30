# Third-party licenses

gridowl itself is proprietary (LICENSE). Dependencies must be permissively
licensed: MIT, BSD, Apache-2.0, PSF, ISC, MPL-2.0 (unmodified). GPL, AGPL and
LGPL code is not imported, linked or copied (D-002).

| Component | License | Used for |
| --- | --- | --- |
| FastAPI, pydantic, pydantic-settings | MIT | HTTP API, validation, settings |
| Starlette, Uvicorn | BSD-3-Clause | ASGI framework and server |
| pytest, pytest-xdist, ruff, pyright | MIT | tests, lint, types (development only) |
| httpx2 (with httpcore2, truststore) | BSD-3-Clause, MIT | HTTP client of the connectors; API tests |
| hatchling, uv | MIT, Apache-2.0/MIT | build, environment (development only) |
| SQLAlchemy, Alembic, Mako | MIT | database access and migrations |
| pg8000 (with scramp, asn1crypto) | BSD-3-Clause, MIT | PostgreSQL driver |
| argon2-cffi (with cffi, pycparser) | MIT, MIT-0, BSD-3-Clause | password hashing |
| cryptography | Apache-2.0 OR BSD-3-Clause | encryption of stored passwords |
| python-dateutil, tzdata | Apache-2.0/BSD, Apache-2.0 | dates (transitive) |
| anyio, h11, idna, click, MarkupSafe and other transitive packages | MIT, BSD-3-Clause | runtime support |
| React, react-router, TanStack Query and Table | MIT | user interface, routing, server state |
| Apache ECharts (with ZRender, tslib) | Apache-2.0, BSD-3-Clause, 0BSD | charts |
| Lucide | ISC | icons |
| Vite 7, plugin-react-swc, SWC, Tailwind CSS 3, PostCSS | MIT, Apache-2.0 | frontend build (development only) |
| TypeScript, Playwright | Apache-2.0 | types, page checks (development only) |
| oxlint, vitest, happy-dom, Testing Library | MIT | lint and tests (development only) |
| pandas, NumPy | BSD-3-Clause (NumPy also 0BSD, MIT, CC0-1.0 parts) | time series |
| openpyxl (with et-xmlfile) | MIT | Excel files |
| python-multipart | Apache-2.0 | file uploads |
| pandas-stubs, types-openpyxl | BSD-3-Clause, Apache-2.0 | types (development only) |

Not added on purpose: ESLint 9 + typescript-eslint (pulls BlueOak-1.0.0),
Tailwind 4 and Vite 8 (Lightning CSS, MPL-2.0), the Inter font file (OFL-1.1).
