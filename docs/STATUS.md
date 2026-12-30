# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** docs/steps/phase-1/07-meter-status-gate.md
**Report counter:** 2/4 finished steps (interim report at 4; phase report at phase end)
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
| 06 Gap handling | docs/steps/phase-1/06-gap-handling.md | done |
| 07 Meter status page (gate) | docs/steps/phase-1/07-meter-status-gate.md | pending |

## Handoff notes (last 3)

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

### 06-gap-handling — done (8095334)
- What exists: metering/gaps.py (`fill_gaps(session, meter, first, last, now)` → `Gaps`, `status(...)`), `Meter.arrival_hours`, job `fill-gaps` (*:25), GET /api/meters/status; TimeSeriesChart (ECharts, lazy), DateRangePicker + lib/range.ts, meters/{MeterReadings,LateMeters,quality}.
- Next step will use: `EnergyChart(buckets, kind, step)`, `useDayRange`, `stepFor`, `qualityOf`; the detail page already has chart, table, filter and export.
- Run: cd backend && uv run pytest -q gridowl/metering/tests/test_gaps.py (sync → late day → fill → replacement)
- Decision: D-032 (when a meter is late, what stands in).
- Open/problem: meters that are only fed by monthly workbooks are "late" between imports; raise their arrival time (at most 168 h).

## Tried and rejected
- TanStack Table with columns rebuilt per render and automatic resets: endless rendering → `autoResetAll: false` in DataTable.

## Needed from the owner (not blocking phase 0–3)
- Font license: may the Inter font file (OFL-1.1) be shipped? Until then the system font is the fallback (D-020).
- TPYS web-service user request and server IP; EPİAŞ test environment access (phase 5–6).
- Aril portal users for the two generation portals (phase 1 step 4, real-sample check only).
