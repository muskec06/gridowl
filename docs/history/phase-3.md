# Phase 3 — history

## Older handoff notes

### phase-3/01-offer-model — done (8a2db59)
- What exists: offers/lots.py (`to_lots`, `to_mwh`), offers/models.py (`Offer`, `OfferHour`, `OfferSettings`), offers/service.py (`create`, `change`, `check`, `approve`, `approved(session, unit, day)`, `compare`), API /api/offers (GET, POST, PUT /{id}, POST /{id}/approve), /api/offer-settings.
- Next step will use: `OfferOut` (hours with lots, forecast and last week; issues with code, level, periods).
- Run: cd backend && uv run pytest -q gridowl/offers
- Decision: D-041.
- Open/problem: price levels have no page yet; until they are set nothing can be approved. Sale offers of plants can be made by hand, their sign is decided at export.

