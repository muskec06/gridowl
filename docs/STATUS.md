# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** docs/steps/phase-9/01-market-parameters.md
**Report counter:** 0/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** docs/reports/2026-12-31-phase-8-phase-end.md
**Finished phases:** 0 (docs/history/phase-0.md), 1 (docs/history/phase-1.md), 2 (docs/history/phase-2.md), 3 (docs/history/phase-3.md), 4 (docs/history/phase-4.md), 7 on the simulator (docs/history/phase-7.md), 8 (docs/history/phase-8.md)

## Phase 9 — Ready for real use

| Step | File | State |
| --- | --- | --- |
| 01 Market parameters and price limits | docs/steps/phase-9/01-market-parameters.md | pending |
| 02 Dates, signs and menu | docs/steps/phase-9/02-dates-signs-menu.md | pending |
| 03 Phone | docs/steps/phase-9/03-phone.md | pending |
| 04 Charge for leaving the schedule (KÜPST) | docs/steps/phase-9/04-schedule-deviation.md | pending |
| 05 Second factor at sign-in | docs/steps/phase-9/05-second-factor.md | pending |
| 06 Workbooks of other portals | docs/steps/phase-9/06-import-mapping.md | pending |
| 07 Shadow run (gate) | docs/steps/phase-9/07-shadow-run-gate.md | pending |

Then phase 10, field readings (docs/PROJECT.md section 7, docs/integrations/field-gateways.md).

**Waiting for the owner:** the gates docs/steps/phase-5/05-test-environment-gate.md and
docs/steps/phase-6/05-tpys-test-system-gate.md (partial): test accounts, permission to call the
test hosts, a server whose IP both accept. They go before any other step once these are there.

## Handoff notes (last 3)

### phase-8/04-role-review — done (7de2fc4)
- What exists: `core/tests/test_access.py` (table of endpoints, `_world`), `core/headers.py`, `core/audit_api.py`, `auth.change_password/end_sessions`, `/api/me/password`, `/api/me/sign-out-everywhere`, `system/AuditLog.tsx`, `account/AccountDrawer.tsx`, workflow `audit`; vitest 4.
- Next step will use: `seed.seed_admin`, `core.auth.HostUser`, `hash_password`, `end_sessions`, `/api/users`, the table in test_access.py.
- Run: `cd backend && uv run pytest -q gridowl/core/tests/test_access.py`
- Decision: D-083, D-084, D-085.
- Open/problem: a person who forgot the password needs an admin (step 05); no second factor yet.

### phase-8/05-second-organization — done (2d159d2)
- What exists: `core/people.py` (`create_organization`, `add_person`, `invite_again`, `change_person`, `choose_password`), `python -m gridowl.organizations`, `/api/users` writes, `/api/welcome`, `offers/first_steps.py`, `account/People.tsx`, `account/FirstSteps.tsx`, `pages/WelcomePage.tsx`; `jobs.claim` is fair between organizations.
- Next step will use: `deploy/compose.yaml`, `scripts/image_check.sh`, `python -m gridowl.backup`, `python -m gridowl.organizations`.
- Run: `cd backend && uv run pytest -q gridowl/offers/tests/test_two_organizations.py`
- Decision: D-086, D-087.
- Open/problem: the link is handed over by the admin; gridowl does not mail it.

### phase-8/06-installation-guide-gate — done (26b827f)
- What exists: `docs/install.md`, `scripts/guide_check.sh` (`--built`, `--browser`), `frontend/guide/first-offer.spec.ts`, `frontend/playwright.guide.ts`, `organizations link EMAIL`.
- Next step will use: `docs/install.md` sections 2 to 5 on the owner's server, section 9 for each connection.
- Run: `bash scripts/guide_check.sh --browser`
- Decision: D-088.
- Open/problem: the guide was walked on this machine and in CI, not yet on the owner's server.

## Tried and rejected
- TanStack Table with columns rebuilt per render and automatic resets: endless rendering → `autoResetAll: false` in DataTable.

## Needed from the owner
- Text of EPDK decision 14907 (step 9/04).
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
