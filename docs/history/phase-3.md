# Phase 3 — history

## Older handoff notes

### phase-3/01-offer-model — done (8a2db59)
- What exists: offers/lots.py (`to_lots`, `to_mwh`), offers/models.py (`Offer`, `OfferHour`, `OfferSettings`), offers/service.py (`create`, `change`, `check`, `approve`, `approved(session, unit, day)`, `compare`), API /api/offers (GET, POST, PUT /{id}, POST /{id}/approve), /api/offer-settings.
- Next step will use: `OfferOut` (hours with lots, forecast and last week; issues with code, level, periods).
- Run: cd backend && uv run pytest -q gridowl/offers
- Decision: D-041.
- Open/problem: price levels have no page yet; until they are set nothing can be approved. Sale offers of plants can be made by hand, their sign is decided at export.

### phase-3/02-offer-grid — done (1e69914)
- What exists: components/HourGrid.tsx (`values`, `onChange`, `changed`, `marked`, `columns`; `readPaste`), offers/{OfferEditor,Versions}.tsx, pages/OffersPage.tsx (prices and warnings in a drawer), masterData/useConsumptionUnit.tsx, `created_by` and `copy_of` in the offers API.
- Next step will use: `offers.service.approved(session, unit, day)`; an export button next to "Approve".
- Run: bash scripts/demo.sh, then Teklifler / Offers
- Decision: D-042.
- Open/problem: unsaved edits are lost without a question when the day or page changes. Step 03 works best with the owner's empty templates.

