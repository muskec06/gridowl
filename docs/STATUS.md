# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** docs/steps/phase-9/04-schedule-deviation.md
**Report counter:** 0/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** docs/reports/2026-12-31-phase-8-phase-end.md
**Finished phases:** 0 (docs/history/phase-0.md), 1 (docs/history/phase-1.md), 2 (docs/history/phase-2.md), 3 (docs/history/phase-3.md), 4 (docs/history/phase-4.md), 7 on the simulator (docs/history/phase-7.md), 8 (docs/history/phase-8.md)

## Phase 9 — Ready for real use

| Step | File | State |
| --- | --- | --- |
| 01 Market parameters and price limits | docs/steps/phase-9/01-market-parameters.md | done |
| 02 Dates, signs and menu | docs/steps/phase-9/02-dates-signs-menu.md | done |
| 03 Phone | docs/steps/phase-9/03-phone.md | done |
| 04 Charge for leaving the schedule (KÜPST) | docs/steps/phase-9/04-schedule-deviation.md | pending |
| 05 Second factor at sign-in | docs/steps/phase-9/05-second-factor.md | pending |
| 06 Workbooks of other portals | docs/steps/phase-9/06-import-mapping.md | pending |
| 07 Shadow run (gate) | docs/steps/phase-9/07-shadow-run-gate.md | pending |

Then phase 10, field readings (docs/PROJECT.md section 7, docs/integrations/field-gateways.md).

**Waiting for the owner:** the gates docs/steps/phase-5/05-test-environment-gate.md and
docs/steps/phase-6/05-tpys-test-system-gate.md (partial): test accounts, permission to call the
test hosts, a server whose IP both accept. They go before any other step once these are there.

## Handoff notes (last 3)

### phase-9/01-market-parameters — done (316e89b)
- What exists: `market/parameters.py` (`Rules.on/price_limits`, `rules`, `add`, `remove`), table `market_parameter`, `/api/market-parameters` (host), `offers.service.has_limits`, issue `prices_limits`, `Offer.prices_current`, Settings > Market rules (`system/MarketParameters.tsx`), simulator limits per day (`sim/demo/market.limit`).
- Next step will use: `shell/DayPicker.tsx`, `components/DateRangePicker.tsx`, `components/RecordForm.tsx`, the side menu in `shell/`.
- Run: `cd backend && uv run pytest -q gridowl/market gridowl/offers`
- Decision: D-091, D-092.
- Open/problem: a decision learned about late cannot be entered for days already past; those come with an update. The lowest price 0 is assumed. When the regulator changes the limit and nobody has entered it, sending is refused and the file has the old one.

### phase-9/02-dates-signs-menu — done (d3cd9e4)
- What exists: `components/DateField.tsx` (`DateField`, `FormDate`) with `Calendar.tsx` and `lib/dayText.ts`; `components/Signed.tsx` (money, gap, imbalance); `meta.sign` of a DataTable column names the sign in the exported heading; `shell/nav.ts` `GROUPS`
- `GET /offers/nearest`; first steps fold (localStorage); a plant without readings says it in a sentence; a failed connection is named in the top bar
- Next step will use: `Sidebar`, `TopBar`, `Page`, `Card`, `Drawer`
- Run: `cd frontend; npx playwright test --trace off dates imbalance settlement`
- Decision: D-093 own date field, D-094 words instead of signs
- Open/problem: the name of a failed connection in the top bar has no browser test

### phase-9/03-phone — done (a4bfa16)
- What exists: `shell/PhoneMenu.tsx` with `NavLinks`, `h-thumb` (44 px) in the Tailwind config, `max-md:` classes in the shared components, manifest and icons in `frontend/public`
- An offer's checks stand above its hours in one column; approved and typed to the total on 390 px in `e2e/sending.spec.ts`
- Next step will use: `market/parameters.py` `Rules.on`, `settlement/imbalance.py`
- Run: `cd frontend; PHONE_SHOTS=1 npx playwright test --trace off phone` (pictures of all pages in out/screenshots)
- Open/problem: measured in Chromium only, not on a real phone; installing needs HTTPS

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
