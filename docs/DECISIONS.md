# Decisions

`D-NNN | date | step | decision | reason`

D-001 | 2026-12-30 | plan | First user is the owner: one supplier portfolio (five consumption meters), one hydro plant in an aggregator's portfolio, one solar plant; nothing owner-specific is hard-coded | product later
D-002 | 2026-12-30 | plan | Proprietary license, all rights reserved; permissive dependencies only; repo public only for CI, private later | owner keeps all commercial rights
D-003 | 2026-12-30 | plan | Simulators first: no real market or OSOS host in code paths until the owner provides access; market writes default to `prepare` mode | writes are financially binding
D-004 | 2026-12-30 | plan | PostgreSQL in deployment, SQLite in tests, portable SQL, no time-series extension | sessions run in temporary containers without Docker; data volume is small
D-005 | 2026-12-30 | plan | Modular monolith: FastAPI + SQLAlchemy backend, React + TypeScript frontend, in-process scheduler with jobs stored in the database | one server, one operator
D-006 | 2026-12-30 | plan | Supplier loop first (meter data → forecast → offer preparation), then generation and market data, then GÖP/TPYS automation, then EPYS | replaces the owner's daily Excel work earliest
D-007 | 2026-12-30 | plan | Forecast is direct (issue-time features), ensemble of three LightGBM members with bias correction, monthly retraining | measured 5.5 % → 4.0 % hourly MAPE on the owner's 2026 data (docs/forecasting.md)
D-008 | 2026-12-30 | plan | Weather forecast and archive are separate series; forecast rows are refreshed on every fetch | the old single-table fill kept 5–6-day-old forecasts
D-009 | 2026-12-30 | plan | Consumption meters enter by monthly Excel import first; their portal's web service is a later connector | owner's choice
D-010 | 2026-12-30 | plan | Missing meter hours are filled from the previous day's same hour, flagged `filled`, replaced on arrival and excluded from training targets | owner's current rule, made explicit
D-011 | 2026-12-30 | plan | Repository language English; UI Turkish and English | same as the owner's other repos
D-012 | 2026-12-30 | plan | The owner enters the generation side's day-ahead offers and KGÜP himself; the generation profile gets the same offer and schedule flow as the supplier profile, the aggregator stays a dated portfolio relation in the data model | owner's answer
D-013 | 2026-12-30 | plan | The solar plant is unlicensed: model plant license type (licensed | unlicensed) from the start; unlicensed plants notify EAK and KGÜP to TPYS but have no own day-ahead sale offer | owner's answer; TPYS rule since 2025-03 → replaced by D-015
D-014 | 2026-12-30 | plan | Deployment server and fixed IP are decided later; nothing before phase 5 depends on them | owner's answer
D-015 | 2026-12-30 | plan | The unlicensed solar plant is monitoring only for now (meter data, generation pages): no offer, KGÜP or EAK flow for it; the license type stays in the model and schedule notification per plant is a setting, off by default for unlicensed plants | owner does not enter KGÜP for it at present
D-016 | 2026-12-30 | phase-0/01 | HTTP client is httpx2 (the maintained successor of httpx) instead of httpx | the test client deprecates httpx; also avoids the MPL-licensed certifi
D-017 | 2026-12-30 | phase-0/02 | PostgreSQL driver is pg8000; database access is synchronous SQLAlchemy sessions | psycopg is LGPL (not allowed); one operator, small data, simpler code
D-018 | 2026-12-30 | phase-0/02 | One linear, numbered migration history in gridowl/migrations (not one per module); CI also runs the migration check on PostgreSQL | foreign keys cross modules; per-module branches bring only merge work
D-019 | 2026-12-30 | phase-0/03 | Frontend lint is oxlint, not ESLint; Tailwind stays on 3 and Vite on 7 | their alternatives pull packages outside the allowed licenses (BlueOak, MPL)
D-020 | 2026-12-30 | phase-0/03 | Inter is first in the font stack but its file is not shipped; the system font is the fallback | font license is OFL-1.1, the owner decides
D-021 | 2026-12-30 | phase-0/03 | Own typed message files (src/i18n) instead of an i18n library; the delivery day lives in the address as `?day=` | two languages, no plural rules needed; a missing TR string is a type error
D-022 | 2026-12-30 | phase-0/04 | Sign-in sessions are database rows (hash of a random cookie value), 12 h idle and 7 days at most, SameSite=Strict cookie; failed sign-ins are throttled per address and e-mail in memory | can be ended at once from the server; one process (D-005)
D-023 | 2026-12-30 | phase-0/04 | The backend serves the built frontend (frontend/dist) from the same origin | one deployable, no cross-origin rules; page checks run against the real backend
D-024 | 2026-12-30 | phase-0/05 | Demo series are functions of seed and hour from a fixed start day; clocks are injected into simulators | tests and demos give the same numbers for any range and date
D-025 | 2026-12-30 | phase-1/01 | Energies and prices are floats in the database and between modules; offers are whole lots | hourly meter values need no decimal arithmetic; rounding happens once, at the lot boundary
D-026 | 2026-12-30 | phase-1/01 | Aggregator relation: `PortfolioMembership` names, per settlement unit and period, the company that acts in the market; the license owner is the default | D-012; keeps other participants out of the tenant model
D-027 | 2026-12-30 | phase-1/01 | Records are deactivated, not deleted, in the UI; Excel export of any table goes through one backend endpoint | history must stay readable; no spreadsheet library in the browser
D-028 | 2026-12-30 | phase-1/02 | A reading is a row per meter, hour and version with one current version (partial unique index); newer real readings win, whatever their source | history is kept; the portal's corrections must arrive
D-029 | 2026-12-30 | phase-1/03 | Excel import is stateless: the browser sends the same files again to confirm; consumption meters' zeros at the end, or while another meter of the import has a value, count as "not arrived"; plants' zeros are values | no half-finished uploads on the server; owner's rule (meter-excel.md)
D-030 | 2026-12-30 | phase-1/04 | Passwords of external systems are encrypted with a key from the environment (GRIDOWL_SECRET_KEY); connectors call only `GRIDOWL_CONNECTOR_HOSTS`, by default the simulators | D-003; a copied database does not give the passwords away
D-031 | 2026-12-30 | phase-1/05 | Schedules are local times ("06:30, 09:15") or "*:MM"; runs are rows in a database queue worked by threads of the app, unique per job and planned time, caught up for at most 6 h | no broker to operate; a restart loses nothing and repeats nothing
D-032 | 2026-12-30 | phase-1/06 | A meter is late when a reading is not here 3 h (per-meter setting) after its hour; a gap takes the same hour of the latest day with a real reading, at most 7 days back, then it is `missing`; hours before the first reading are left alone | makes D-010 exact; a fill never feeds another fill
