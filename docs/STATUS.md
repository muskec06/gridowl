# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** docs/steps/phase-8/01-deployment-package.md
**Report counter:** 0/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** docs/reports/2026-12-31-phase-7-phase-end.md
**Finished phases:** 0 (docs/history/phase-0.md), 1 (docs/history/phase-1.md), 2 (docs/history/phase-2.md), 3 (docs/history/phase-3.md), 4 (docs/history/phase-4.md), 7 on the simulator (docs/history/phase-7.md)

## Phase 8 — Hardening and deployment

| Step | File | State |
| --- | --- | --- |
| 01 Deployment package | docs/steps/phase-8/01-deployment-package.md | pending |
| 02 Backups and restore | docs/steps/phase-8/02-backups.md | pending |
| 03 Monitoring | docs/steps/phase-8/03-monitoring.md | pending |
| 04 Role and security review | docs/steps/phase-8/04-role-review.md | pending |
| 05 Second organization | docs/steps/phase-8/05-second-organization.md | pending |
| 06 Installation guide (gate) | docs/steps/phase-8/06-installation-guide-gate.md | pending |

**Open from phases 5 and 6:** the gates docs/steps/phase-5/05-test-environment-gate.md and
docs/steps/phase-6/05-tpys-test-system-gate.md are partial and wait for the owner: test accounts,
permission to call the test hosts, a server whose IP both accept. Tables: docs/history.

## Handoff notes (last 3)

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

## Tried and rejected
- TanStack Table with columns rebuilt per render and automatic resets: endless rendering → `autoResetAll: false` in DataTable.

## Needed from the owner (blocks only phase 5 step 05)
- Font license: may the Inter font file (OFL-1.1) be shipped? Until then the system font is the fallback (D-020).
- Empty templates of the hourly-offer (GÖP) and KGÜP screens; the file layouts are assumed until then (D-043).
- TPYS web-service user request and server IP; EPİAŞ test environment access (phase 5–6).
- EPİAŞ account and the word to call the real Transparency service; until then prices come from the simulator.
- Aril portal users for the two generation portals, or one recorded answer (real-sample check of phase 1 step 4).
- Open-Meteo: the free service is for non-commercial use; a paid plan or another source before real weather is switched on (phase 2 works on the simulator).
- EPYS documentation or account; is the balance group shared with other participants?
- Mail server for notifications (docs/integrations/mail.md); until then the simulator keeps the messages.
