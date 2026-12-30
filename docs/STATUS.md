# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** docs/steps/phase-5/03-send-offer.md
**Report counter:** 2/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** docs/reports/2026-12-30-phase-4-phase-end.md
**Finished phases:** 0 (docs/history/phase-0.md), 1 (docs/history/phase-1.md), 2 (docs/history/phase-2.md), 3 (docs/history/phase-3.md), 4 (docs/history/phase-4.md)

## Phase 5 — GÖP automation

| Step | File | State |
| --- | --- | --- |
| 01 CAS sign-in | docs/steps/phase-5/01-cas-sign-in.md | done |
| 02 GÖP gateway and simulator | docs/steps/phase-5/02-gop-gateway.md | done |
| 03 Send an approved offer | docs/steps/phase-5/03-send-offer.md | pending |
| 04 Matching results | docs/steps/phase-5/04-results.md | pending |
| 05 EPİAŞ test environment (gate) | docs/steps/phase-5/05-test-environment-gate.md | pending |

## Handoff notes (last 3)

### phase-4/05-market-page-gate — done (dedec4b)
- What exists: `GET /api/market?day=`, `GET /api/plants/{id}/income?day=` (`generation/income.py`), `market.service.market_day/month_mean`, `metering.service.plant_generation`; frontend `MarketPage`, `market/DirectionStrip`, `generation/PlantIncome`, `useDayLink`; `PlaceholderPage` is gone, every menu page exists.
- Next step will use: `connectors/transparency.py` (its ticket handling moves to `connectors/cas.py`), `ConnectorAccount`.
- Run: `cd frontend && npx playwright test --trace off e2e/market.spec.ts`
- Decision: D-052 (income estimate).
- Open/problem: found by the walk and fixed: plant links lost the chosen day, stepped charts did not draw the last hour. Phase 5 writes to a market system, only in the simulator until the owner allows more.

### phase-5/01-cas-sign-in — done (9dc7abe)
- What exists: `connectors/cas.py` (`CasClient.ticket/service_ticket/sign_in/forget`, `TicketStore`), account kind `gop`, `connectors.service.test_account`, setting `cas_url`, `sim/cas` (`CasSimulator.knows/use`, one instance for all simulators), docs/integrations/epias-cas.md.
- Next step will use: `CasClient.service_ticket(service)` per request, `connectors.service._using(account, settings)`, `CasSimulator.use(st, service)`.
- Run: `cd backend && uv run pytest -q gridowl/connectors`
- Decision: D-053.
- Open/problem: what `service` must be for GÖP is assumed. The HTTP library logged addresses, which hold the TGT: silenced in `connectors/http.py`, guarded by a test.

### phase-5/02-gop-gateway — done (97e01fe)
- What exists: `OfferGateway` in connectors/base.py (`is_open`, `price_limits`, `trading_limit`, `offer`, `history`, `send_offer(day, periods, transaction)`), `connectors/gop.py`, `connectors.service.offer_gateway(account, settings, mode)`, `http.send_once`, `sim/gop` (`GopSimulator.lose_next_answer`, in tests `sim_http.app.state.gop`).
- Next step will use: `offer_gateway(account, settings, WriteMode.APPROVE)`, `OfferPeriod(period, (OfferPoint(price, lots), …))`, error `connector_unknown`.
- Run: `cd backend && uv run pytest -q gridowl/connectors/tests/test_offer_gateway.py`
- Decision: D-054 (never sent twice).
- Open/problem: an offer belongs to the participant, not to a unit: step 03 must net the units. Opening hours, limits and the 401 are assumed (epias-gop.md).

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
