# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** docs/steps/phase-3/04-today.md
**Report counter:** 3/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** docs/reports/2026-12-30-phase-2-phase-end.md
**Finished phases:** 0 (docs/history/phase-0.md), 1 (docs/history/phase-1.md), 2 (docs/history/phase-2.md)

## Phase 3 — Offer preparation

| Step | File | State |
| --- | --- | --- |
| 01 Offer model | docs/steps/phase-3/01-offer-model.md | done |
| 02 Offer grid page | docs/steps/phase-3/02-offer-grid.md | done |
| 03 Export files | docs/steps/phase-3/03-exports.md | done |
| 04 Today | docs/steps/phase-3/04-today.md | pending |
| 05 Notifications | docs/steps/phase-3/05-notifications.md | pending |
| 06 Supplier loop (gate) | docs/steps/phase-3/06-supplier-loop-gate.md | pending |

## Handoff notes (last 3)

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

## Tried and rejected
- TanStack Table with columns rebuilt per render and automatic resets: endless rendering → `autoResetAll: false` in DataTable.

## Needed from the owner (not blocking phase 0–3)
- Font license: may the Inter font file (OFL-1.1) be shipped? Until then the system font is the fallback (D-020).
- TPYS web-service user request and server IP; EPİAŞ test environment access (phase 5–6).
- Aril portal users for the two generation portals, or one recorded answer (real-sample check of phase 1 step 4).
- Open-Meteo: the free service is for non-commercial use; a paid plan or another source before real weather is switched on (phase 2 works on the simulator).
