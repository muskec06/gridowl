# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** phase-0/05-simulators-demo
**Report counter:** 0/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** docs/reports/2026-12-30-phase-0-interim.md
**Finished phases:** none

## Phase 0 — Foundation

| Step | File | State |
| --- | --- | --- |
| 01 Backend skeleton | docs/steps/phase-0/01-backend-skeleton.md | done |
| 02 Database layer | docs/steps/phase-0/02-database.md | done |
| 03 Frontend skeleton | docs/steps/phase-0/03-frontend-skeleton.md | done |
| 04 Auth and roles | docs/steps/phase-0/04-auth.md | done |
| 05 Simulators and demo data (gate) | docs/steps/phase-0/05-simulators-demo.md | pending |

## Handoff notes (last 3)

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

## Tried and rejected
- (none)

## Needed from the owner (not blocking phase 0–3)
- Font license: may the Inter font file (OFL-1.1) be shipped? Until then the system font is the fallback (D-020).
- TPYS web-service user request and server IP; EPİAŞ test environment access (phase 5–6).
- Aril portal users for the two generation portals (phase 1 step 4, real-sample check only).
