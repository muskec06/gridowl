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

