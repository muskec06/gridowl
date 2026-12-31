# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** docs/steps/phase-8/05-second-organization.md
**Report counter:** 0/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** docs/reports/2026-12-31-phase-8-interim.md
**Finished phases:** 0 (docs/history/phase-0.md), 1 (docs/history/phase-1.md), 2 (docs/history/phase-2.md), 3 (docs/history/phase-3.md), 4 (docs/history/phase-4.md), 7 on the simulator (docs/history/phase-7.md)

## Phase 8 — Hardening and deployment

| Step | File | State |
| --- | --- | --- |
| 01 Deployment package | docs/steps/phase-8/01-deployment-package.md | done |
| 02 Backups and restore | docs/steps/phase-8/02-backups.md | done |
| 03 Monitoring | docs/steps/phase-8/03-monitoring.md | done |
| 04 Role and security review | docs/steps/phase-8/04-role-review.md | done |
| 05 Second organization | docs/steps/phase-8/05-second-organization.md | pending |
| 06 Installation guide (gate) | docs/steps/phase-8/06-installation-guide-gate.md | pending |

**Open from phases 5 and 6:** the gates docs/steps/phase-5/05-test-environment-gate.md and
docs/steps/phase-6/05-tpys-test-system-gate.md are partial and wait for the owner: test accounts,
permission to call the test hosts, a server whose IP both accept. Tables: docs/history.

## Handoff notes (last 3)

### phase-8/02-backups — done (24bc31e)
- What exists: module `backup` (`vault` sealed stream, `service.create/check/restore/listed/late/thin_out`, `keeper.Keeper`, `python -m gridowl.backup`), `GRIDOWL_BACKUP_DIR` (compose: `GRIDOWL_BACKUP_PLACE`), `/api/backups`, `core.auth.HostUser` and `Me.host`, `Event.admins_only`, `events.of_installation`, Settings > System (`system/BackupCard`).
- Next step will use: `app.state.workers` (name → thread with `heart`), `app.state.keeper`, `events.of_installation`, the tab `system`.
- Run: `bash scripts/image_check.sh` (backup and restore on PostgreSQL)
- Decision: D-078, D-079, D-080.
- Open/problem: where copies outside the server are kept is the owner's decision; the tests of the way back need GRIDOWL_TEST_POSTGRES_URL (CI has it).

### phase-8/03-monitoring — done (b03f54c)
- What exists: module `system` (`service.disks/sources`, `/api/system`), `core/logs.py` (`configure`, `RequestLog`, X-Request-ID), `jobs.service.late_kinds`, `connectors.service.silent`, `events.of_installation/of_jobs`, notifications `job_late`, `source_silent`, `disk_full`, `system/SystemState.tsx`.
- Next step will use: `core/auth.py` (`HostUser`, `AdminUser`, `OperatorUser`), `app.routes`, `core/tests/test_auth.py` (PUBLIC).
- Run: `cd backend && uv run pytest -q gridowl/system gridowl/core`
- Decision: D-081, D-082.
- Open/problem: when the whole server is away nobody is told; that needs a service outside (cost, owner).

### phase-8/04-role-review — done (7de2fc4)
- What exists: `core/tests/test_access.py` (table of endpoints, `_world`), `core/headers.py`, `core/audit_api.py`, `auth.change_password/end_sessions`, `/api/me/password`, `/api/me/sign-out-everywhere`, `system/AuditLog.tsx`, `account/AccountDrawer.tsx`, workflow `audit`; vitest 4.
- Next step will use: `seed.seed_admin`, `core.auth.HostUser`, `hash_password`, `end_sessions`, `/api/users`, the table in test_access.py.
- Run: `cd backend && uv run pytest -q gridowl/core/tests/test_access.py`
- Decision: D-083, D-084, D-085.
- Open/problem: a person who forgot the password needs an admin (step 05); no second factor yet.

## Tried and rejected
- TanStack Table with columns rebuilt per render and automatic resets: endless rendering → `autoResetAll: false` in DataTable.

## Needed from the owner (blocks only phase 5 step 05)
- Font license: may the Inter font file (OFL-1.1) be shipped? Until then the system font is the fallback (D-020).
- Empty templates of the hourly-offer (GÖP) and KGÜP screens; the file layouts are assumed until then (D-043).
- TPYS web-service user request and server IP; EPİAŞ test environment access (phase 5–6).
- EPİAŞ account and the word to call the real Transparency service; until then prices come from the simulator.
- Aril portal users for the two generation portals, or one recorded answer (real-sample check of phase 1 step 4).
- Open-Meteo: the free service is for non-commercial use; a paid plan or another source before real weather is switched on (phase 2 works on the simulator).
- EPYS documentation or account; is the balance group shared with other participants?
- Mail server for notifications (docs/integrations/mail.md); until then the simulator keeps the messages.
