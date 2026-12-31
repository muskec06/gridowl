# Phase 9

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
