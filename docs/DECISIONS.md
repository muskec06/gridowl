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
