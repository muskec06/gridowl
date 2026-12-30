# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** docs/steps/phase-2/01-weather.md
**Report counter:** 0/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** docs/reports/2026-12-30-phase-1-phase-end.md
**Finished phases:** 0 (docs/history/phase-0.md), 1 (docs/history/phase-1.md)

## Phase 2 — Consumption forecasting

| Step | File | State |
| --- | --- | --- |
| 01 Weather | docs/steps/phase-2/01-weather.md | pending |
| 02 Holiday calendar | docs/steps/phase-2/02-holidays.md | pending |
| 03 Feature builder | docs/steps/phase-2/03-features.md | pending |
| 04 Training and model registry | docs/steps/phase-2/04-training.md | pending |
| 05 Backtest | docs/steps/phase-2/05-backtest.md | pending |
| 06 Daily forecast run | docs/steps/phase-2/06-daily-run.md | pending |
| 07 Forecast page (gate) | docs/steps/phase-2/07-forecast-page-gate.md | pending |

## Handoff notes (last 3)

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

## Tried and rejected
- TanStack Table with columns rebuilt per render and automatic resets: endless rendering → `autoResetAll: false` in DataTable.

## Needed from the owner (not blocking phase 0–3)
- Font license: may the Inter font file (OFL-1.1) be shipped? Until then the system font is the fallback (D-020).
- TPYS web-service user request and server IP; EPİAŞ test environment access (phase 5–6).
- Aril portal users for the two generation portals, or one recorded answer (real-sample check of phase 1 step 4).
- Open-Meteo: the free service is for non-commercial use; a paid plan or another source before real weather is switched on (phase 2 works on the simulator).
