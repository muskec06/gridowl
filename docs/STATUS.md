# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** docs/steps/phase-7/04-monthly-report.md
**Report counter:** 3/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** docs/reports/2026-12-30-phase-6-phase-end.md
**Finished phases:** 0 (docs/history/phase-0.md), 1 (docs/history/phase-1.md), 2 (docs/history/phase-2.md), 3 (docs/history/phase-3.md), 4 (docs/history/phase-4.md)

## Phase 7 — Settlement and reports

| Step | File | State |
| --- | --- | --- |
| 01 EPYS gateway and approved data | docs/steps/phase-7/01-epys-gateway.md | done |
| 02 OSOS against EPYS | docs/steps/phase-7/02-osos-epys-comparison.md | done |
| 03 Imbalance | docs/steps/phase-7/03-imbalance.md | done |
| 04 Monthly report | docs/steps/phase-7/04-monthly-report.md | pending |
| 05 Invoice items and collateral (gate) | docs/steps/phase-7/05-invoice-collateral-gate.md | pending |

**Open from phases 5 and 6:** the gates docs/steps/phase-5/05-test-environment-gate.md and
docs/steps/phase-6/05-tpys-test-system-gate.md are partial and wait for the owner: test accounts,
permission to call the test hosts, a server whose IP both accept. Tables: docs/history.

## Handoff notes (last 3)

### phase-7/01-epys-gateway — done (e2d71c4)
- What exists: `connectors/epys.py` (`EpysClient`: `versions`, `approved_meters`), `connectors.service.settlement_source`, `sim/epys` (one unread meter, one 2 % higher, one with a gap), module `settlement/` (tables `settlement`, `settled_meter`, `settled_reading`; `service.latest`, `fetch`), job `settlement-data` (daily, 13 months back), `Meter.code` (EIC).
- Next step will use: `settlement.service.latest(session, party_id, period)`, `SettledMeter.code` = `Meter.code`.
- Run: `cd backend && uv run pytest -q gridowl/settlement gridowl/connectors`
- Decision: D-066, D-067.
- Open/problem: the EPYS documentation page answers 404; paths and fields are assumed. The demo has no EPYS connection yet (step 02).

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

## Tried and rejected
- TanStack Table with columns rebuilt per render and automatic resets: endless rendering → `autoResetAll: false` in DataTable.

## Needed from the owner (blocks only phase 5 step 05)
- Font license: may the Inter font file (OFL-1.1) be shipped? Until then the system font is the fallback (D-020).
- Empty templates of the hourly-offer (GÖP) and KGÜP screens; the file layouts are assumed until then (D-043).
- TPYS web-service user request and server IP; EPİAŞ test environment access (phase 5–6).
- EPİAŞ account and the word to call the real Transparency service; until then prices come from the simulator.
- Aril portal users for the two generation portals, or one recorded answer (real-sample check of phase 1 step 4).
- Open-Meteo: the free service is for non-commercial use; a paid plan or another source before real weather is switched on (phase 2 works on the simulator).
- Mail server for notifications (docs/integrations/mail.md); until then the simulator keeps the messages.
