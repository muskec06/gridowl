# Phase 1 — history

## Steps

| Step | File | State |
| --- | --- | --- |
| 01 Master data | docs/steps/phase-1/01-master-data.md | done |
| 02 Hourly readings store | docs/steps/phase-1/02-readings-store.md | done |
| 03 Meter Excel import | docs/steps/phase-1/03-excel-import.md | done |
| 04 Aril connector | docs/steps/phase-1/04-aril-connector.md | done |
| 05 Jobs | docs/steps/phase-1/05-jobs.md | done |
| 06 Gap handling | docs/steps/phase-1/06-gap-handling.md | done |
| 07 Meter status page (gate) | docs/steps/phase-1/07-meter-status-gate.md | done |

## Older handoff notes

### 01-master-data — done (45c6840)
- What exists: core/records.py (`OwnedRecord`, `get_own`, `list_own`, `create`, `update` with audit), core/errors.py (`Problem(code)`), core/export.py, metering/{models,schemas,service,api}.py, sim/demo/seed.py (`seed_master_data`); frontend DataTable, Drawer, RecordForm, Tabs, CommandPalette, masterData/ (field lists drive forms and tables), Meters list and detail, Settings tabs.
- Next step will use: `Meter`, `get_own(session, Meter, id, user)`; `Problem` codes become `error.<code>` strings in i18n.
- Run: bash scripts/demo.sh
- Decision: D-025 (floats), D-026 (aggregator relation), D-027 (no delete, server-side Excel export).

### 02-readings-store — done (056b484)
- What exists: metering/readings.py (`HourValue`, `compare`, `store(session, meter, values, source)` → `StoreResult`, `total(...)` → `Bucket`, `values(...)`), `MeterReading`, GET /api/meters/{id}/readings and /api/readings/total (`from`, `to`, `step`).
- Measured, five meters × one year (43 800 rows): store 0.9 s SQLite / 2.9 s PostgreSQL; totals by hour, day or month under 0.2 s on both.
- Next step will use: `compare` for the import preview, `store` for the confirm; the caller commits and writes one audit row per import.
- Run: cd backend && uv run pytest -q gridowl/metering
- Decision: D-028 (versions, newest real reading wins).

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

### 06-gap-handling — done (8095334)
- What exists: metering/gaps.py (`fill_gaps(session, meter, first, last, now)` → `Gaps`, `status(...)`), `Meter.arrival_hours`, job `fill-gaps` (*:25), GET /api/meters/status; TimeSeriesChart (ECharts, lazy), DateRangePicker + lib/range.ts, meters/{MeterReadings,LateMeters,quality}.
- Next step will use: `EnergyChart(buckets, kind, step)`, `useDayRange`, `stepFor`, `qualityOf`; the detail page already has chart, table, filter and export.
- Run: cd backend && uv run pytest -q gridowl/metering/tests/test_gaps.py (sync → late day → fill → replacement)
- Decision: D-032 (when a meter is late, what stands in).
- Open/problem: meters that are only fed by monthly workbooks are "late" between imports; raise their arrival time (at most 168 h).

### phase-1/07-meter-status-gate — done (789d32b)
- What exists: metering/gaps.py `reading_rate`, GET /api/readings/rate, HeatStrip, meters/Portfolio.tsx, last reading per meter; sim/demo/load.py: demo.sh starts with three imported months and the portals fetched.
- Walkthrough on demo data: import → sync → late day → fill → replacement works (`test_late_day_of_the_demo_portal`, e2e import and gaps, `demo.sh --check`).
- Next step will use: `ConnectorAccount`-style clients in connectors/, `JobKind`, `Site.latitude/longitude`; sim/demo/weather.py has `archive` and `forecast(issued_at, …)`.
- Run: bash scripts/demo.sh → Meters
- Open/problem: Open-Meteo's free service is for non-commercial use; the owner decides before it is switched on.

### phase-2/01-weather — done (6ed78e4)
- What exists: connectors/openmeteo.py (`OpenMeteoClient`), connectors/http.py `send` (retries), sim/openmeteo, sim/app.py (all simulators in one process), weather/service.py (`fetch_forecast`, `fetch_archive`, `actual(session, site_id, start, end)`, `known_at(…, moment)`), jobs `weather-forecast` and `weather-archive`, Settings → Sites.
- Next step will use: nothing of it; step 03 uses `known_at` for the issue and `actual` for training.
- Run: bash scripts/demo.sh → Settings → Sites
- Decision: D-033 (issues are kept, known at T, one weather service per installation).
- Fixed on the way: DataTable kept old values when names or states arrived after the rows (now tested).
- Open/problem: the first archive run fetches three years per site; the real service is off until the owner decides.

