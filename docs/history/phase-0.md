# Phase 0 — history

## Older handoff notes

### plan — done
- What exists: docs only (PROJECT, forecasting, ui, integrations/*, DECISIONS D-001…D-011), scripts/check.sh (docs check), CI.
- Next step will use: nothing yet; step 01 creates `backend/` and replaces the body of scripts/check.sh.
- Run: bash scripts/check.sh
- Decision: owner's answers recorded as D-012 (owner enters generation offers and KGÜP), D-015 (unlicensed solar plant: monitoring only, no KGÜP for now), D-014 (server later).

### 01-backend-skeleton — done (1015ed2)
- What exists: backend/gridowl/app.py (`create_app`), settings.py (`get_settings`), core/api.py (health), empty module packages, scripts/setup.sh, check.sh, check_headers.py, progress.py, CI.
- Next step will use: `Settings` for the database URL; tests live in `gridowl/<module>/tests/`; repo root is on the test path, so `import sim` works.
- Run: bash scripts/setup.sh && bash scripts/check.sh
- Decision: D-016 (httpx2).

