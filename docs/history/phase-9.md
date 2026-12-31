# Phase 9 — Ready for real use: table and older handoff notes

## Phase 9 — Ready for real use

| Step | File | State |
| --- | --- | --- |
| 01 Market parameters and price limits | docs/steps/phase-9/01-market-parameters.md | done |
| 02 Dates, signs and menu | docs/steps/phase-9/02-dates-signs-menu.md | done |
| 03 Phone | docs/steps/phase-9/03-phone.md | done |
| 04 Charge for leaving the schedule (KÜPST) | docs/steps/phase-9/04-schedule-deviation.md | done |
| 05 Second factor at sign-in | docs/steps/phase-9/05-second-factor.md | done |
| 06 Workbooks of other portals | docs/steps/phase-9/06-import-mapping.md | done |
| 07 Shadow run (gate) | docs/steps/phase-9/07-shadow-run-gate.md | done |

## Handoff notes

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
