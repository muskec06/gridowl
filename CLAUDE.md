# gridowl — Claude Code rules

gridowl is a daily operations desk for small electricity market participants
in Türkiye: hourly meter data (OSOS), consumption forecasting, day-ahead
offers (EPİAŞ GÖP), schedule notifications (TEİAŞ TPYS) and settlement
checks (EPİAŞ EPYS). First user: the owner's own supplier portfolio and
generation plants; later a commercial product. Detail: docs/PROJECT.md
(never read top to bottom, see below).

## Scope guard (most important rule)
- Simulators first. Until the owner says otherwise in chat, code and tests
  talk only to the simulators in `sim/`. Never call a real OSOS, EPİAŞ,
  TEİAŞ host from tests or CI. Open-Meteo is the one real service allowed,
  and only outside tests.
- Writes to a market system (offer, KGÜP, EAK) are financially binding.
  Every such connector has three modes: `prepare` (file/table only),
  `approve` (a person confirms), `auto`. Default is `prepare`; `auto` is
  never enabled by code, only by an owner setting.
- No real data in the repo: no credentials, EIC codes, meter numbers,
  company or person names, real consumption or generation series. Demo data
  is generated (`sim/demo`). Private data lives in `data/private/`
  (git-ignored).
- License hygiene: gridowl is proprietary (LICENSE). Do not copy code from
  other projects. New dependencies must be MIT/BSD/Apache-2.0/PSF/ISC;
  anything else: stop and ask. Record each in docs/licenses.md.
- gridowl is not a copy of any existing product: own UI, own wording.

## Core rules
- Modular monolith: `backend/gridowl/<module>/`, one module per domain
  (core, metering, weather, forecast, offers, market, connectors, jobs).
  A module talks to another only through its `service.py` functions.
- Every external system is a connector behind an interface in
  `connectors/base.py`; the simulator and the real client implement the
  same interface and pass the same contract tests.
- Time: store UTC, show Europe/Istanbul. A market day is 24 local hours;
  period 1 = 00:00–01:00 local. Never use naive datetimes.
- Units inside: energy MWh, power MW, price TRY/MWh. Lot = 0.1 MWh; convert
  only at the offer boundary, rounding rule in one function.
- Meter readings carry a quality flag (measured, estimated, filled, missing)
  and a version; a later reading replaces a filled one, history is kept.
- Forecasts are reproducible: features use only data known at issue time;
  each run stores issue time, model version and inputs' hash.
- Every write that leaves the system or changes an offer is in the audit log.
- UI: one design system (docs/ui.md); no page ships without loading, empty
  and error states; TR and EN strings from the first page.
- No secrets in the repo; secrets come from environment or the secrets table.

## Tools
- Backend: Python 3.12, uv, FastAPI, SQLAlchemy 2, Alembic, pydantic v2,
  ruff, pyright (strict on `backend/gridowl/`), pytest. PostgreSQL in
  deployment, SQLite in tests (D-004).
- Forecast: LightGBM, pandas, numpy.
- Frontend: React + TypeScript + Vite, TanStack Query/Table, ECharts,
  Tailwind with design tokens, vitest, Playwright for page checks.
- Header for every source file:
  `# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary`
  `# Copyright (C) 2026 Mustafa Keceli`
  (`//` comments in TypeScript.)

## Commands (set up in phase 0)
- bash scripts/setup.sh    (container is temporary: run at the START of every session)
- bash scripts/check.sh    (lint + types + fast tests, backend and frontend; summaries only)
- bash scripts/guide_check.sh --browser    (docs/install.md walked through; needs Docker)
- bash scripts/demo.sh     (simulators + demo data + app on localhost)
- python3 scripts/progress.py    (progress summary; raw data for reports)

## Session routine

### Reading order (only these)
1. docs/STATUS.md — next step and the latest handoff notes
2. docs/DECISIONS.md — permanent decisions
3. docs/steps/<phase>/<NN>-*.md — definition of the step
4. The integration note the step names (docs/integrations/*.md), if any
5. Code files named in the handoff note and the files you will touch
Do not read docs/PROJECT.md, docs/forecasting.md or docs/ui.md top to
bottom; grep the section you need. Do not scan the whole repo.

### One step
- Each session does ONE step, then the next while quota lasts. Do not touch
  what the step file lists under "Out of scope".
- If a step is too big for one session, split the step file into NNa/NNb,
  add both to STATUS, do only NNa.
- When unsure, take the most reasonable option, write it in the handoff note
  and continue. A choice with lasting effect also goes into DECISIONS.md.
- Stop and ask where a product, cost, external service, real-credential or
  license decision is needed.

### Token discipline
- Read files in a targeted way (grep, line ranges); never read the same file
  twice.
- `pytest -q`, `ruff check --quiet`; write long logs to /tmp and look only at
  the last lines or the errors. scripts/check.sh already does this.
- Never read large files (lock files, CSV data, PDFs, build output). Use a
  short command that prints counts or a summary.
- UI work: check a page with one Playwright screenshot, not by reading
  generated markup.
- Final message to the user: at most 10 lines — what was done, test status,
  commit hash, next step. Do not repeat code or file contents.

### main is always green
- Push to main only when check.sh is clean. No pull requests.
- When a step is finished: check → commit → `git push origin main`.

### Unfinished step
Before stopping because context is nearly full or a problem cannot be solved:
- Tests green: commit + push main; mark the step "partial" in STATUS.
- Tests red: commit + push to branch `wip/<step-name>`; on main update only
  STATUS ("partial, code on wip/<step-name>").
- In both cases write a "Left" list in the handoff note.

### Handoff note (after every step, in STATUS.md, at most 8 lines)
```
### <step-name> — done|partial (<commit-hash>)
- What exists: <file/module> (<key function/class>), ...
- Next step will use: <interface/signature>
- Run: <one command>
- Decision: <if any; if permanent also in DECISIONS.md>
- Open/problem: <if any>
- Left: <only for a partial step>
```

### STATUS.md upkeep (keep it small)
- STATUS.md holds only the current phase table, the LAST 3 handoff notes and
  "Tried and rejected" (at most 5 lines: approach that failed + why).
- Older handoff notes move to docs/history/<phase>.md; so does the phase
  table when the phase ends.
- The last step of each phase (the gate) also writes the step files of the
  next phase from docs/PROJECT.md section 7 and builds its table in STATUS.

### DECISIONS.md
- One line per decision: `D-NNN | date | step | decision | reason (short)`.
- A changed decision is not deleted; append "→ replaced by D-MMM".
- Past 60 lines, move replaced decisions to docs/history/decisions-archive.md.

### Reporting
- At the end of every phase (required), after every 4 finished steps, or when
  the user asks for a "rapor".
- docs/reports/YYYY-MM-DD-<phase>-<interim|phase-end>.md, at most 40 lines,
  in the docs/reports/TEMPLATE.md format.
- A report is not a separate session; it goes into the same push as the step
  that triggered it.

### Language
- Everything in the repository is English: code, comments, commit messages,
  docs, STATUS, decisions, reports. UI strings exist in Turkish and English.
- Reply to the user in Turkish.

## Current phase
All planned phases are built; what is left waits for the owner (docs/STATUS.md).
