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
