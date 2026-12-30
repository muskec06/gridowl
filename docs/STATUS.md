# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** docs/steps/phase-1/06-gap-handling.md
**Report counter:** 1/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** docs/reports/2026-12-30-phase-1-interim.md
**Finished phases:** 0 (docs/history/phase-0.md)

## Phase 1 — Master data and metering

| Step | File | State |
| --- | --- | --- |
| 01 Master data | docs/steps/phase-1/01-master-data.md | done |
| 02 Hourly readings store | docs/steps/phase-1/02-readings-store.md | done |
| 03 Meter Excel import | docs/steps/phase-1/03-excel-import.md | done |
| 04 Aril connector | docs/steps/phase-1/04-aril-connector.md | done |
| 05 Jobs | docs/steps/phase-1/05-jobs.md | done |
| 06 Gap handling | docs/steps/phase-1/06-gap-handling.md | pending |
| 07 Meter status page (gate) | docs/steps/phase-1/07-meter-status-gate.md | pending |

## Handoff notes (last 3)

### 03-excel-import — done (49dae12)
- What exists: connectors/meter_excel.py (`parse_name`, `parse`, `arrived`), metering/imports.py (`import_workbooks(..., confirm)`), POST /api/imports/meter-excel, FileDrop, meters/ImportDrawer.tsx.
- Next step will use: the pattern "values → `readings.store` → one audit row"; `FileProblem`/`Problem` codes → `error.<code>` strings.
- Run: bash scripts/demo.sh, then import the files of out/demo/meters on the Meters page.
- Decision: D-029 (stateless import, which zeros count as not arrived).
- Open/problem: a consumption meter that is really at 0 while others run is treated as late; if the owner has such a meter it needs a per-meter setting.

### 04-aril-connector — done (b2f6c98)
- What exists: connectors/aril.py (`ArilClient`), connectors/service.py (`meter_source(account, settings)`, `remote_meters`, `make_http`), `ConnectorAccount`, core/secrets.py, metering/service.py `sync_meter(session, meter, first, last, settings, user)`, POST /api/meters/{id}/sync, Settings → Connections, health dots; contract tests in connectors/tests/test_meter_source.py.
- Next step will use: `sync_meter` as the first job kind; conftest `sim_http` + `sim_clock` put the simulator in memory.
- Run: bash scripts/demo.sh → Settings → Connections → Test
- Decision: D-030 (encryption key, allowed hosts).
- Open/problem: real `St` values, time format and units are assumptions until a recorded sample exists (sim/aril/app.py header).

### 05-jobs — done (6b3a12a)
- What exists: jobs/ (`Scheduler`, `JobRun`, schedule.py), jobs/registry.py (`JobKind`, `JobContext.log/.fail`), gridowl/job_kinds.py, metering/jobs.py `METER_SYNC`, core/jobs.py `SESSION_CLEANUP`, /api/jobs, pages/JobsPage.tsx.
- Next step will use: a new kind = function(JobContext) → counts, listed in job_kinds.py, plus the strings `job.<kind>` and `count.<name>`.
- Run: bash scripts/demo.sh → Jobs → Run now
- Decision: D-031 (schedule text, database queue).
- Open/problem: one app process is assumed; two would share the queue safely but have not been tested.

## Tried and rejected
- TanStack Table with columns rebuilt per render and automatic resets: endless rendering → `autoResetAll: false` in DataTable.

## Needed from the owner (not blocking phase 0–3)
- Font license: may the Inter font file (OFL-1.1) be shipped? Until then the system font is the fallback (D-020).
- TPYS web-service user request and server IP; EPİAŞ test environment access (phase 5–6).
- Aril portal users for the two generation portals (phase 1 step 4, real-sample check only).
