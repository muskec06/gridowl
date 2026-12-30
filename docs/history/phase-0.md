# Phase 0 — history

## Steps

| Step | File | State |
| --- | --- | --- |
| 01 Backend skeleton | docs/steps/phase-0/01-backend-skeleton.md | done |
| 02 Database layer | docs/steps/phase-0/02-database.md | done |
| 03 Frontend skeleton | docs/steps/phase-0/03-frontend-skeleton.md | done |
| 04 Auth and roles | docs/steps/phase-0/04-auth.md | done |
| 05 Simulators and demo data (gate) | docs/steps/phase-0/05-simulators-demo.md | done |

## Older handoff notes

### plan — done
- What exists: docs only (PROJECT, forecasting, ui, integrations/*, DECISIONS D-001…D-011), scripts/check.sh (docs check), CI.
- Next step will use: nothing yet; step 01 creates `backend/` and replaces the body of scripts/check.sh.
- Run: bash scripts/check.sh
- Decision: owner's answers recorded as D-012 (owner enters generation offers and KGÜP), D-015 (unlicensed solar plant: monitoring only, no KGÜP for now), D-014 (server later).

### 01-backend-skeleton — done (1015ed2)
- What exists: backend/gridowl/app.py (`create_app`), settings.py (`get_settings`), core/api.py (health), empty module packages, scripts/setup.sh, check.sh, check_headers.py, progress.py, CI.
- Next step will use: `Settings` for the database URL; tests live in `gridowl/<module>/tests/`; repo root is on the test path, so `import sim` works.
- Run: bash scripts/setup.sh && bash scripts/check.sh
- Decision: D-016 (httpx2).

### 02-database — done (acc17ef)
- What exists: core/db.py (`Base`, `RecordMixin`, `UtcDateTime`, `str_enum`, `SessionDep`), core/time.py (`day_hours`, `market_day_period`, …), core/models.py (Organization, User, AuditLog), gridowl/migrations, conftest.py (`session`, `app`, `client`).
- Next step will use: `SessionDep`; new models module → import it in gridowl/models.py, then `scripts/migrate.sh new "message"`.
- Run: bash scripts/migrate.sh
- Decision: D-017 (pg8000, sync sessions), D-018 (one migration history).

### 03-frontend-skeleton — done (1f3a8c2)
- What exists: frontend/src: design/tokens.css, shell/ (`Shell`, `Page`, `Card`, nav.ts), components/ (Button, IconButton, StatusBadge, StatCard, EmptyState, ErrorState, Skeleton, Toast, Menu), preferences.tsx (`usePreferences` → t, locale, theme), lib/ (format, day), api/client.ts (`api<T>()`).
- Next step will use: `api<T>(path, init)`, TopBar user menu, `PAGES` in shell/nav.ts; e2e specs in frontend/e2e (screenshots in out/screenshots).
- Run: cd frontend && npm run e2e -- --trace off
- Decision: D-019 (oxlint, Tailwind 3, Vite 7), D-020 (Inter not shipped), D-021 (own message files).
- Open/problem: command palette (docs/ui.md Shell) is in no step yet; add it to a phase 1 step.

### 04-auth — done (8a9a86f)
- What exists: core/auth.py (`CurrentUser`, `AdminUser`, `OperatorUser`, `require_role`, `own()`), core/audit.py (`record`), core/spa.py, gridowl/seed.py (`seed_admin`), LoginPage, SettingsPage (users), api/auth.ts (`useMe`), conftest `sign_in(role)`.
- Next step will use: register new module routers inside `protected` in app.py (all need a user); every write calls `audit.record(...)` before commit; e2e/server.mjs seeds the demo admin.
- Run: GRIDOWL_ADMIN_EMAIL=.. GRIDOWL_ADMIN_PASSWORD=.. GRIDOWL_ORGANIZATION=.. python -m gridowl.seed
- Decision: D-022 (database sessions), D-023 (backend serves the frontend).
- Open/problem: users can be listed but not yet created or edited in the UI; one organization per user, the switcher comes with the second organization (phase 8).

### 05-simulators-demo (gate) — done (ea55932)
- What exists: sim/demo (weather `archive`/`forecast`, consumption `METERS`/`arrived`, generation `PLANTS`, excel `write_months`), sim/aril/app.py (`create_app(clock)`, portals a and b), connectors/base.py (all interfaces), scripts/demo.sh.
- Gate result: demo.sh --check signs in to the app and lists the portal's subscriptions; workbooks for three months are written.
- Next step will use: `METERS`, `PLANTS` for the demo seed; the simulator's answer format has assumptions listed at the top of sim/aril/app.py.
- Run: bash scripts/demo.sh (or --check)
- Decision: D-024 (demo values depend on seed and hour only).

