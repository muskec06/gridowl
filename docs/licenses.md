# Third-party licenses

gridowl itself is proprietary (LICENSE). Dependencies must be permissively
licensed: MIT, BSD, Apache-2.0, PSF, ISC, MPL-2.0 (unmodified). GPL, AGPL and
LGPL code is not imported, linked or copied (D-002), except the libquadmath inside SciPy's wheel (D-036).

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
| segno | BSD-3-Clause | QR code for the authenticator app |
| python-dateutil, tzdata | Apache-2.0/BSD, Apache-2.0 | dates (transitive) |
| anyio, h11, idna, click, MarkupSafe and other transitive packages | MIT, BSD-3-Clause | runtime support |
| React, react-router, TanStack Query and Table | MIT | user interface, routing, server state |
| Apache ECharts (with ZRender, tslib) | Apache-2.0, BSD-3-Clause, 0BSD | charts |
| Lucide | ISC | icons |
| Vite 7, plugin-react-swc, SWC, Tailwind CSS 3, PostCSS | MIT, Apache-2.0 | frontend build (development only) |
| TypeScript, Playwright | Apache-2.0 | types, page checks (development only) |
| oxlint, vitest, happy-dom, Testing Library | MIT | lint and tests (development only) |
| pandas, NumPy | BSD-3-Clause (NumPy also 0BSD, MIT, CC0-1.0 parts) | time series |
| LightGBM, Narwhals | MIT | forecast models; uses the system's libgomp (GPL-3.0 with the GCC runtime exception) |
| SciPy | BSD-3-Clause; its wheel ships libgfortran (GPL-3.0 with the GCC runtime exception) and libquadmath (LGPL-2.1+), unmodified | needed by LightGBM; accepted by the owner (D-036) |
| openpyxl (with et-xmlfile) | MIT | Excel files |
| python-multipart | Apache-2.0 | file uploads |
| pandas-stubs, types-openpyxl | BSD-3-Clause, Apache-2.0 | types (development only) |

The container image is built on the server where it runs and is not handed out, so the Debian
packages of its base images (python, node, postgres: partly GPL) are used, not distributed. Before
an image is given to a customer, their license texts and sources need a decision of the owner.

Not added on purpose: ESLint 9 + typescript-eslint (pulls BlueOak-1.0.0),
Tailwind 4 and Vite 8 (Lightning CSS, MPL-2.0), the Inter font file (OFL-1.1).
