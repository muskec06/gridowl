# Phase 7 — Settlement and reports: table and older handoff notes

## Phase 7 — Settlement and reports

| Step | File | State |
| --- | --- | --- |
| 01 EPYS gateway and approved data | docs/steps/phase-7/01-epys-gateway.md | done |
| 02 OSOS against EPYS | docs/steps/phase-7/02-osos-epys-comparison.md | done |
| 03 Imbalance | docs/steps/phase-7/03-imbalance.md | done |
| 04 Monthly report | docs/steps/phase-7/04-monthly-report.md | done |
| 05 Invoice items and collateral (gate) | docs/steps/phase-7/05-invoice-collateral-gate.md | done |

### phase-7/02-osos-epys-comparison — done (1697fb9)
- What exists: `settlement/comparison.py` (`of_month`, `hours`, `history`, `changed_since`), `/api/settlement/{months,comparison,comparison/{meter}}`, notification `settlement_changed`, page `/settlement` (`pages/SettlementPage`, `settlement/{MeterTable,MeterHours}`), demo connection `sim.demo.seed.connect_epys`.
- Next step will use: `metering.readings`, `offers.results` (matched volume), `market.service.hours` (PTF, SMF), `settlement.service.latest`.
- Run: `cd backend && uv run pytest -q gridowl/settlement`
- Decision: D-068, D-069.
- Open/problem: the simulated EPYS shows every demo meter to one participant.

### phase-7/03-imbalance — done (e3f0eb4)
- What exists: `settlement/imbalance_price.py` (`price`, dated coefficients), `settlement/imbalance.py` (`participants`, `of_days` → `Day`/`Hour`), `offers.service.position`, `schedules.service.instructed`, API `/api/settlement/imbalance/{participants,month,day}`, page `/imbalance`, card on Today, `sim/demo/trading.py` (demo results and prices of past days).
- Next step will use: `imbalance.of_days(session, party, first, last)` (sums per participant; matched volume at `Hour.ptf`), `comparison.of_month`.
- Run: `cd backend && uv run pytest -q gridowl/settlement`
- Decision: D-070 (price rule and sources), D-071 (netting and inputs), D-072 (cost).
- Open/problem: bilateral contracts and intraday trades are not known here; a unit's hour needs a value of every active meter, so days before a meter joined stay empty; the simulator still offers up to 3400 TRY/MWh, the market 7500 from 2027-01-01.

### phase-7/04-monthly-report — done (e6b9e62)
- What exists: `settlement/report.py` (`of_month` → `Report`: `UnitMonth`, `Totals`, `Reason`, `Settled` with `Parts`), `settlement/report_file.py` (`excel`), `SettlementSource.settled_hours`, table `settled_imbalance` (0028), `core.export.sheets`, API `/api/settlement/report[/file]`, page `/report`.
- Next step will use: `report.of_month`, `connectors/epys.py` (paths and fields in one place), `sim/epys/app.py` (`_details`).
- Run: `cd backend && uv run pytest -q gridowl/settlement`
- Decision: D-073 (participant and unit), D-074 (parts of a difference).
- Open/problem: settlements stored before migration 0028 have no detail; the EPYS fields are assumed.

### phase-7/05-invoice-collateral-gate — done (a3236ab)
- What exists: `settlement/payments.py` (`fetch_invoices`, `fetch_collateral`, `due`, `short`), tables `settlement_invoice`, `collateral_state` (0029), job `payments` (hourly), `/api/settlement/payments`, page `/payments`, notifications `invoice_due` and `collateral_short`, `SettlementSource.invoices/collateral`.
- Next step will use: `gridowl/settings.py`, `gridowl/app.py`, `gridowl/migrate.py`, `core/spa.py`, scripts/setup.sh.
- Run: `bash scripts/demo.sh --check`
- Decision: D-075.
- Open/problem: EPYS fields for invoices and collateral are assumed; whether EPYS says that an invoice is paid is not known.

### phase-8/01-deployment-package — done (ce2c4ae)
- What exists: `Dockerfile`, `deploy/compose.yaml`, `deploy/env.example`, `gridowl/serve.py`, `settings.problems`, `core/heartbeat.py`, `/api/health` with `parts` (503 when one is down), `scripts/image_check.sh`, CI job `image`.
- Next step will use: volumes `db` and `data` (`/data/models`), `GRIDOWL_SECRET_KEY`, user 10001, read-only root with `/tmp`.
- Run: `bash scripts/image_check.sh`
- Decision: D-076, D-077.
- Open/problem: licenses of the base images need a word of the owner before an image is handed to a customer.

