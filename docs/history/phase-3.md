# Phase 3 — history

## Steps

| Step | File | State |
| --- | --- | --- |
| 01 Offer model | docs/steps/phase-3/01-offer-model.md | done |
| 02 Offer grid page | docs/steps/phase-3/02-offer-grid.md | done |
| 03 Export files | docs/steps/phase-3/03-exports.md | done |
| 04 Today | docs/steps/phase-3/04-today.md | done |
| 05 Notifications | docs/steps/phase-3/05-notifications.md | done |
| 06 Supplier loop (gate) | docs/steps/phase-3/06-supplier-loop-gate.md | done |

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

### phase-3/03-exports — done (02a2f79)
- What exists: offers/files.py (`hourly_offer`, `schedule`, `file_name`), offers/service.py (`export`, `exports`), metering `notifies(session, unit)`, POST /api/offers/{id}/files/{hourly_offer|schedule}, `exports` in OfferOut, offers/Files.tsx.
- Next step will use: `offers.service.approved` and `exports(session, offer)` for "exported" (audit rows: `at`, `user_id`, `after.kind`).
- Run: cd backend && uv run pytest -q gridowl/offers
- Decision: D-043.
- Open/problem: both layouts are ASSUMED until the owner's empty templates are seen; also whether a consumption unit is notified by the KGÜP file.

