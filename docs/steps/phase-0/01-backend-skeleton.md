# 01 — Backend skeleton

**Goal:** An empty but working backend, setup and check scripts, CI.

**To do**
- `backend/pyproject.toml` (uv, hatchling), Python 3.12; deps fastapi, uvicorn, pydantic-settings; dev deps ruff, pyright, pytest, httpx.
- Package `backend/gridowl/` with `app.py` (`create_app()`), `settings.py` (env prefix `GRIDOWL_`), `core/api.py` with `GET /api/health` → `{"status":"ok","version":...}`. Empty sub-packages for the modules in CLAUDE.md "Core rules".
- `scripts/setup.sh`: idempotent, run at the start of every session: `uv sync` in backend (and `npm ci` in frontend once it exists). At most 10 lines of output, detail in /tmp/setup.log.
- `scripts/check.sh`: keep the docs check, add ruff, ruff format --check, pyright, pytest -q; logs in /tmp/check-*.log, print one summary line each or the first 20 error lines, last line `check: OK|FAIL`.
- `.github/workflows/ci.yml`: run the same checks on push.
- SPDX + copyright header in every source file; fill docs/licenses.md.
- Test: health endpoint through the app factory.

**Done when:** `bash scripts/setup.sh` and `bash scripts/check.sh` are clean; pushed.

**Out of scope:** database, auth, frontend, any domain model.
