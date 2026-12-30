# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** phase-0/01-backend-skeleton
**Report counter:** 0/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** none
**Finished phases:** none

## Phase 0 — Foundation

| Step | File | State |
| --- | --- | --- |
| 01 Backend skeleton | docs/steps/phase-0/01-backend-skeleton.md | pending |
| 02 Database layer | docs/steps/phase-0/02-database.md | pending |
| 03 Frontend skeleton | docs/steps/phase-0/03-frontend-skeleton.md | pending |
| 04 Auth and roles | docs/steps/phase-0/04-auth.md | pending |
| 05 Simulators and demo data (gate) | docs/steps/phase-0/05-simulators-demo.md | pending |

## Handoff notes (last 3)

### plan — done
- What exists: docs only (PROJECT, forecasting, ui, integrations/*, DECISIONS D-001…D-011), scripts/check.sh (docs check), CI.
- Next step will use: nothing yet; step 01 creates `backend/` and replaces the body of scripts/check.sh.
- Run: bash scripts/check.sh
- Decision: owner's answers recorded as D-012 (owner enters generation offers and KGÜP), D-015 (unlicensed solar plant: monitoring only, no KGÜP for now), D-014 (server later).

## Tried and rejected
- (none)

## Needed from the owner (not blocking phase 0–3)
- TPYS web-service user request and server IP; EPİAŞ test environment access (phase 5–6).
- Aril portal users for the two generation portals (phase 1 step 4, real-sample check only).
