# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** phase-1/02-readings-store
**Report counter:** 1/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** docs/reports/2026-12-30-phase-0-phase-end.md
**Finished phases:** 0 (docs/history/phase-0.md)

## Phase 1 — Master data and metering

| Step | File | State |
| --- | --- | --- |
| 01 Master data | docs/steps/phase-1/01-master-data.md | done |
| 02 Hourly readings store | docs/steps/phase-1/02-readings-store.md | pending |
| 03 Meter Excel import | docs/steps/phase-1/03-excel-import.md | pending |
| 04 Aril connector | docs/steps/phase-1/04-aril-connector.md | pending |
| 05 Jobs | docs/steps/phase-1/05-jobs.md | pending |
| 06 Gap handling | docs/steps/phase-1/06-gap-handling.md | pending |
| 07 Meter status page (gate) | docs/steps/phase-1/07-meter-status-gate.md | pending |

## Handoff notes (last 3)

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

### 01-master-data — done (45c6840)
- What exists: core/records.py (`OwnedRecord`, `get_own`, `list_own`, `create`, `update` with audit), core/errors.py (`Problem(code)`), core/export.py, metering/{models,schemas,service,api}.py, sim/demo/seed.py (`seed_master_data`); frontend DataTable, Drawer, RecordForm, Tabs, CommandPalette, masterData/ (field lists drive forms and tables), Meters list and detail, Settings tabs.
- Next step will use: `Meter`, `get_own(session, Meter, id, user)`; `Problem` codes become `error.<code>` strings in i18n.
- Run: bash scripts/demo.sh
- Decision: D-025 (floats), D-026 (aggregator relation), D-027 (no delete, server-side Excel export).

## Tried and rejected
- TanStack Table with columns rebuilt per render and automatic resets: endless rendering → `autoResetAll: false` in DataTable.

## Needed from the owner (not blocking phase 0–3)
- Font license: may the Inter font file (OFL-1.1) be shipped? Until then the system font is the fallback (D-020).
- TPYS web-service user request and server IP; EPİAŞ test environment access (phase 5–6).
- Aril portal users for the two generation portals (phase 1 step 4, real-sample check only).
