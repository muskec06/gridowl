# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** docs/steps/phase-3/06-supplier-loop-gate.md
**Report counter:** 1/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** docs/reports/2026-12-30-phase-3-interim.md
**Finished phases:** 0 (docs/history/phase-0.md), 1 (docs/history/phase-1.md), 2 (docs/history/phase-2.md)

## Phase 3 — Offer preparation

| Step | File | State |
| --- | --- | --- |
| 01 Offer model | docs/steps/phase-3/01-offer-model.md | done |
| 02 Offer grid page | docs/steps/phase-3/02-offer-grid.md | done |
| 03 Export files | docs/steps/phase-3/03-exports.md | done |
| 04 Today | docs/steps/phase-3/04-today.md | done |
| 05 Notifications | docs/steps/phase-3/05-notifications.md | done |
| 06 Supplier loop (gate) | docs/steps/phase-3/06-supplier-loop-gate.md | pending |

## Handoff notes (last 3)

### phase-3/03-exports — done (02a2f79)
- What exists: offers/files.py (`hourly_offer`, `schedule`, `file_name`), offers/service.py (`export`, `exports`), metering `notifies(session, unit)`, POST /api/offers/{id}/files/{hourly_offer|schedule}, `exports` in OfferOut, offers/Files.tsx.
- Next step will use: `offers.service.approved` and `exports(session, offer)` for "exported" (audit rows: `at`, `user_id`, `after.kind`).
- Run: cd backend && uv run pytest -q gridowl/offers
- Decision: D-043.
- Open/problem: both layouts are ASSUMED until the owner's empty templates are seen; also whether a consumption unit is notified by the KGÜP file.

### phase-3/04-today — done (8ecce2d)
- What exists: offers/today.py (`steps(session, unit, day, deadlines, now)`, `Step`, `Deadlines`, `deadlines_of`), GET /api/today, GET/PUT /api/deadlines, pages/TodayPage.tsx, components/DeadlineChip.tsx (`countdown`, `useNow`).
- Next step will use: `today.steps` for "deadline near without an approved offer"; `forecast.units(session, organization_id)`.
- Run: bash scripts/demo.sh, then Bugün / Today
- Decision: D-044.
- Open/problem: plants have no loop yet (phase 4). Step 05 can be built on the simulator; which mail server is used is the owner's decision.

### phase-3/05-notifications — done (1fc01fe)
- What exists: notify/{models,events,texts,service,watcher,api}.py (`events.current`, `service.record`, `deliver`, `Watcher.look`), connectors/smtp.py (`Notifier`, `SmtpNotifier`), sim/mail/server.py, notify/{Bell,Choices}.tsx, /api/notifications, /api/notification-settings.
- Next step will use: nothing new; the bell shows "no approved offer" until the loop is walked.
- Run: cd backend && uv run pytest -q gridowl/notify gridowl/connectors
- Decision: D-045.
- Open/problem: encrypted connections are untested (docs/integrations/mail.md); old rows are never deleted.

## Tried and rejected
- TanStack Table with columns rebuilt per render and automatic resets: endless rendering → `autoResetAll: false` in DataTable.

## Needed from the owner (not blocking phase 0–3)
- Font license: may the Inter font file (OFL-1.1) be shipped? Until then the system font is the fallback (D-020).
- TPYS web-service user request and server IP; EPİAŞ test environment access (phase 5–6).
- Aril portal users for the two generation portals, or one recorded answer (real-sample check of phase 1 step 4).
- Open-Meteo: the free service is for non-commercial use; a paid plan or another source before real weather is switched on (phase 2 works on the simulator).
- Mail server for notifications (docs/integrations/mail.md); until then the simulator keeps the messages.
