# gridowl — project plan

Grep the section you need; do not read top to bottom.

## 1. Purpose

Close the daily loop of a small market participant without spreadsheets:

1. collect hourly meter data,
2. forecast tomorrow,
3. prepare and send the day-ahead offer,
4. notify the schedule (KGÜP) and availability (EAK),
5. compare what happened with what was offered and with settlement.

First user is the owner (D-001): one supplier organization with five
consumption meters in one district, one licensed run-of-river hydro plant in
an aggregator's portfolio and one unlicensed solar plant. Today the supplier side runs on
portal downloads, Python scripts and Excel. Later gridowl is sold as a
product, so nothing owner-specific is hard-coded.

Not in scope: intraday trading board, trading bots, retail billing of
end customers, ancillary services, SCADA (control). Reading meters and
analysers in the field is in scope from phase 10 (D-090); switching or
setting anything there is not.

## 2. Two profiles

| | Supplier (consumption portfolio) | Generation plant |
| --- | --- | --- |
| Meter data | consumption meters (OSOS) | plant meter (OSOS), later site data |
| Day-ahead (GÖP) | forecast → price-independent hourly purchase offer | plan → hourly sale offer entered by the owner (D-012); unlicensed plants have none and are monitoring only for now (D-015) |
| TPYS | consumption KGÜP (negative), by 15:30 the day before | generation KGÜP and EAK |
| EPYS | approved withdrawal, supplier settlement | approved supply, generation settlement |
| Imbalance | matched purchase − actual consumption | actual generation − matched sale |

The data model separates "license owner" from "organization that acts in the
market" with dated portfolio membership (aggregator case).

## 3. Modules

| Module | Content | Phase |
| --- | --- | --- |
| core | organizations, users, roles, audit log, settings, i18n, secrets table | 0–1 |
| metering | sites, meters, settlement units (UEVÇB), hourly readings with quality flag and version, gap rules, Excel import | 1 |
| connectors | interface + simulator + real client per external system | 1– |
| weather | Open-Meteo forecast and archive as two series, refresh rules | 2 |
| forecast | holiday calendar, features, training, model registry, backtest, daily run | 2 |
| offers | forecast → lot table, manual edit, versions, validation, GÖP Excel and KGÜP CSV export | 3 |
| market | PTF, SMF, system direction; market overview | 4 |
| generation | plant dashboards, availability, maintenance | 4 |
| jobs | scheduler, run history, manual trigger, backfill | 1– |
| notify | e-mail (later Telegram): missing data, forecast ready, window closing, send failed | 3– |
| settlement | EPYS approved meter data, imbalance, monthly reports | 7 |

## 4. Architecture

- Modular monolith, one deployable: FastAPI backend + React frontend +
  PostgreSQL, Docker Compose. Single server in Türkiye with a fixed IP
  (TPYS web service access is granted per IP).
- `backend/gridowl/<module>/`: `models.py`, `schemas.py`, `service.py`,
  `api.py`, `tests/`. Cross-module calls go through `service.py`.
- `connectors/base.py` defines `MeterSource`, `WeatherSource`,
  `MarketData`, `OfferGateway`, `ScheduleGateway`, `SettlementSource`.
  Each real client has a simulator twin in `sim/` and shared contract tests.
- Jobs are rows in the database (schedule, last run, result); the scheduler
  is in-process. Every run is recorded and can be re-run for a past day.
- Time series are plain tables keyed by (series id, timestamp UTC, version);
  volumes are small (hourly, tens of series), so no time-series extension
  (D-004).
- Module registry: each module declares menu entries, permissions, jobs and
  migrations in one manifest, so a new module does not edit core.

## 5. External systems

One note per system in docs/integrations/. Summary:

| System | Direction | Access | Note |
| --- | --- | --- | --- |
| Aril OSOS portals (two distribution companies) | read | portal user, JWT, REST | aril-osos.md |
| Third OSOS portal (consumption meters) | read | monthly Excel export for now | meter-excel.md |
| Open-Meteo | read | public, no key | open-meteo.md |
| EPİAŞ GÖP | read + write | CAS TGT + service ticket, REST | epias-gop.md |
| TEİAŞ TPYS (DGP) | read + write | web-service user per IP; SOAP + REST | tpys-dgp.md |
| EPİAŞ EPYS | read | CAS TGT, REST | epys.md |
| EPİAŞ Transparency | read | TGT, REST | epias-transparency.md |

## 6. Quality bars

- Forecast: docs/forecasting.md section "Gates".
- UI: docs/ui.md section "Definition of done for a page".
- Connectors: contract tests pass against the simulator; a recorded sample
  of the real response is added when the owner provides access.
- Every phase ends with a gate step that runs the demo end to end.

## 7. Phases and steps

One step = one session. The gate step of a phase writes the next phase's
step files from this list.

### Phase 0 — Foundation
1. Backend skeleton: uv project, FastAPI app factory, settings, health
   endpoint, setup.sh, check.sh, CI.
2. Database layer: SQLAlchemy, Alembic, organization and user models,
   SQLite test fixture.
3. Frontend skeleton: Vite + React + TS, design tokens, app shell (sidebar,
   top bar, theme switch, TR/EN), vitest, Playwright smoke.
4. Auth and roles: login, session, seeded admin, protected routes, audit log.
5. Simulators and demo data (gate): `sim/` package, synthetic consumption,
   hydro and solar series, `scripts/demo.sh`; write phase 1 steps.

### Phase 1 — Master data and metering
1. Organizations, sites, meters, settlement units: models, API, list/detail
   pages with the standard table component.
2. Hourly readings store: quality flag, versions, replace-on-arrival rule,
   query API (range, aggregate).
3. Meter Excel import: the monthly per-meter export format (Time, Date,
   Consumption, Generation), any number of meters, idempotent.
4. Aril connector against the simulator: token, subscriptions, hourly
   consumptions, status mapping to quality flags.
5. Jobs: scheduler, run history page, manual trigger, backfill.
6. Gap handling: detect missing or late meters, fill from previous day same
   hour marked `filled`, replace when real data arrives, show in UI.
7. Meter status page (gate): reading-rate heat map, last reading per meter,
   portfolio total with "complete/incomplete" badge; write phase 2 steps.

### Phase 2 — Consumption forecasting
1. Weather module: Open-Meteo client, forecast and archive stored as
   separate series, daily refresh, never overwrite archive with forecast.
2. Holiday calendar: fixed and moving public holidays with a day type
   (eve, first day, other), editable.
3. Feature builder: direct, issue-time features (docs/forecasting.md).
4. Training and model registry: LightGBM, native model file, metadata,
   monthly retrain job.
5. Backtest harness: issue-time simulation, metrics table, comparison with
   naive baselines; runs in CI on demo data.
6. Daily forecast run: ensemble + bias correction, stored with issue time.
7. Forecast page (gate): forecast vs actual chart, error by day/hour,
   model versions, backtest summary; write phase 3 steps.

### Phase 3 — Offer preparation
1. Offer model: delivery day, versions, lot table, price levels from
   min/max price parameters, validation (limits, rounding).
2. Offer grid page: Excel-like editing, copy/paste, totals, diff between
   versions, forecast overlay.
3. Exports: GÖP hourly-offer Excel template, TPYS KGÜP CSV template.
4. "Today" dashboard: checklist of the daily loop with deadlines.
5. Notifications: e-mail on forecast ready, data missing, window closing.
6. Gate: supplier loop end to end on demo data without leaving the app;
   write phase 4 steps.

### Phase 4 — Generation and market data
Plant pages (hydro, solar), availability and maintenance, transparency
connector (PTF, SMF, system direction) with simulator, market overview.

### Phase 5 — GÖP automation
CAS auth module, GÖP gateway vs simulator, send in `approve` mode, results
fetch, then real test environment when the owner provides access.

### Phase 6 — TPYS automation
KGÜP (SOAP) and EAK (REST) gateway vs simulator, post-send verification,
instructions and SMF queries.

### Phase 7 — Settlement and reports
EPYS approved meter data, OSOS vs EPYS comparison, imbalance view, monthly
income/cost report, invoice and collateral follow-up.

### Phase 8 — Hardening and deployment
Backups, monitoring, role review, installation guide, second organization.

### Phase 9 — Ready for real use
From the review of 2026-12-31. Steps: docs/steps/phase-9.
Market parameters and price limits; dates, signs and menu; phone; charge for
leaving the schedule (KÜPST); second factor; workbooks of other portals;
shadow run against the offers really given.

### Phase 10 — Field readings
Meters and energy analysers read on site through a gateway
(docs/integrations/field-gateways.md). There is no device yet: every step works against the
simulator `sim/field`, and what only a device can show waits for one.
1. Devices and intake: a device with its own key, HTTPS intake for batches,
   raw values with a retention time, simulator `sim/field` (outage, repeated
   and late batches, wrong clock, counter reset and change of meter).
2. Counters to energy: quarter hours and hours from counter differences,
   multipliers (current and voltage transformers), quality `field`; compared
   with OSOS per day; stands in for a late OSOS hour before the previous-day
   rule and is replaced by it.
3. Live page: power, voltage, power factor, reactive share of the month,
   state of every device; told when a device is silent, a plant stands still
   in daylight or the reactive limit comes near.
4. Profile InHand IG502: script for its Device Supervisor, setup guide, sample
   messages; tested against `sim/field`.
5. Profile Teltonika RUT956 / TRB246: Data to Server settings, setup guide.
6. Forecast and plan with fresh data: the hours that OSOS does not have yet at
   issue time; measured gain in the backtest.
7. Gate: one gateway on a real site for two weeks beside OSOS; report.

### Later, each needs the owner's decision
Generation forecast (solar, run of river) → intraday correction proposal →
balance responsible group → quarter-hour settlement (not before 2028) → phone
messages through a service → open API. Not planned: automatic intraday
trading, billing of end customers, battery optimization.
