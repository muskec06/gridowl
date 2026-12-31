# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** docs/steps/phase-9/07-shadow-run-gate.md
**Report counter:** 1/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** docs/reports/2026-12-31-phase-9-interim.md
**Finished phases:** 0 (docs/history/phase-0.md), 1 (docs/history/phase-1.md), 2 (docs/history/phase-2.md), 3 (docs/history/phase-3.md), 4 (docs/history/phase-4.md), 7 on the simulator (docs/history/phase-7.md), 8 (docs/history/phase-8.md)

## Phase 9 — Ready for real use

| Step | File | State |
| --- | --- | --- |
| 01 Market parameters and price limits | docs/steps/phase-9/01-market-parameters.md | done |
| 02 Dates, signs and menu | docs/steps/phase-9/02-dates-signs-menu.md | done |
| 03 Phone | docs/steps/phase-9/03-phone.md | done |
| 04 Charge for leaving the schedule (KÜPST) | docs/steps/phase-9/04-schedule-deviation.md | done |
| 05 Second factor at sign-in | docs/steps/phase-9/05-second-factor.md | done |
| 06 Workbooks of other portals | docs/steps/phase-9/06-import-mapping.md | done |
| 07 Shadow run (gate) | docs/steps/phase-9/07-shadow-run-gate.md | pending |

Then phase 10, field readings (docs/PROJECT.md section 7, docs/integrations/field-gateways.md).

**Waiting for the owner:** the gates docs/steps/phase-5/05-test-environment-gate.md and
docs/steps/phase-6/05-tpys-test-system-gate.md (partial): test accounts, permission to call the
test hosts, a server whose IP both accept. They go before any other step once these are there.

## Handoff notes (last 3)

### phase-9/04-schedule-deviation — done (c10eee9)
- What exists: `settlement/deviation.py` (`of_days`, `of_month`, `left_schedule`), `schedules.service.final`, tolerance and share kinds in `market/parameters.py`, `/api/settlement/deviation/month`, `imbalance/Deviation.tsx`, notification `left_schedule`
- Next step will use: `core/auth.py` `sign_in`, `core/people.py`, `core/secrets.py`
- Run: `cd backend; uv run pytest -q gridowl/settlement/tests/test_deviation.py`
- Decision: D-095
- Open/problem: consumption pays from 2027-01-01, so the page shows nothing for it before; assumptions in docs/integrations/epys.md

### phase-9/05-second-factor — done (75f2fc0)
- What exists: `core/second_factor.py` (`start`, `confirm`, `verify`, `reset`, `change_rules`), `auth.SignedInUser` (own account only) beside `CurrentUser`, `audit.refuse_own`, `/api/me/second-factor*`, `/api/organization-rules`, `account/SecondFactor.tsx`, `account/Rules.tsx`
- Next step will use: `metering/imports.py`, `connectors/meter_excel.py`
- Run: `cd backend; uv run pytest -q gridowl/core/tests/test_second_factor.py`
- Decision: D-096, D-097
- Open/problem: the QR code was not scanned with a real phone; attempts are counted in one process (D-005)

### phase-9/06-import-mapping — done (c1a8acd)
- What exists: `connectors/meter_layout.py` (`Layout`, `read`, `fits`, `guess`), `metering/imports.py` (one report per file and meter, `trial`, `chosen`), `ImportLayout`, `/api/import-layouts`, `/api/imports/inspect`, `meters/LayoutForm.tsx`, `records.delete`
- Next step will use: `settlement/imbalance.py`, `connectors/meter_layout.open_book`
- Run: `cd backend; uv run pytest -q gridowl/connectors/tests/test_meter_layout.py gridowl/metering/tests/test_imports.py`
- Decision: D-098
- Open/problem: not tried with a real file of another portal; hours as columns, `.xls` and CSV are not read

## Tried and rejected
- TanStack Table with columns rebuilt per render and automatic resets: endless rendering → `autoResetAll: false` in DataTable.

## Needed from the owner
- Make, model and protocol of the meters, analysers and inverters on site; the grid company's consent where the settlement meter's port is used (phase 10).
- The repository is public and docs/forecasting.md holds summary figures of the own portfolio: make it private?
- Font license: may the Inter font file (OFL-1.1) be shipped? Until then the system font is the fallback (D-020).
- Empty templates of the hourly-offer (GÖP) and KGÜP screens; the file layouts are assumed until then (D-043).
- TPYS web-service user request and server IP; EPİAŞ test environment access (phase 5–6).
- EPİAŞ account and the word to call the real Transparency service; until then prices come from the simulator.
- Aril portal users for the two generation portals, or one recorded answer (real-sample check of phase 1 step 4).
- Open-Meteo: the free service is for non-commercial use; a paid plan or another source before real weather is switched on (phase 2 works on the simulator).
- EPYS documentation or account; is the balance group shared with other participants?
- A server (cost), and a place outside it for the backup copies; a service outside that asks whether it is up.
- Years of own hourly consumption in `data/private/`, to measure the forecast on real data.
- Mail server for notifications (docs/integrations/mail.md); until then the simulator keeps the messages.
