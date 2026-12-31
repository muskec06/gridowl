# Phase 8 — Hardening and deployment: table and older handoff notes

## Phase 8 — Hardening and deployment

| Step | File | State |
| --- | --- | --- |
| 01 Deployment package | docs/steps/phase-8/01-deployment-package.md | done |
| 02 Backups and restore | docs/steps/phase-8/02-backups.md | done |
| 03 Monitoring | docs/steps/phase-8/03-monitoring.md | done |
| 04 Role and security review | docs/steps/phase-8/04-role-review.md | done |
| 05 Second organization | docs/steps/phase-8/05-second-organization.md | done |
| 06 Installation guide (gate) | docs/steps/phase-8/06-installation-guide-gate.md | done |

### phase-8/01-deployment-package — done (ce2c4ae)
- What exists: `Dockerfile`, `deploy/compose.yaml`, `deploy/env.example`, `gridowl/serve.py`, `settings.problems`, `core/heartbeat.py`, `/api/health` with `parts` (503 when one is down), `scripts/image_check.sh`, CI job `image`.
- Next step will use: volumes `db` and `data` (`/data/models`), `GRIDOWL_SECRET_KEY`, user 10001, read-only root with `/tmp`.
- Run: `bash scripts/image_check.sh`
- Decision: D-076, D-077.
- Open/problem: licenses of the base images need a word of the owner before an image is handed to a customer.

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

### phase-8/05-second-organization — done (2d159d2)
- What exists: `core/people.py` (`create_organization`, `add_person`, `invite_again`, `change_person`, `choose_password`), `python -m gridowl.organizations`, `/api/users` writes, `/api/welcome`, `offers/first_steps.py`, `account/People.tsx`, `account/FirstSteps.tsx`, `pages/WelcomePage.tsx`; `jobs.claim` is fair between organizations.
- Next step will use: `deploy/compose.yaml`, `scripts/image_check.sh`, `python -m gridowl.backup`, `python -m gridowl.organizations`.
- Run: `cd backend && uv run pytest -q gridowl/offers/tests/test_two_organizations.py`
- Decision: D-086, D-087.
- Open/problem: the link is handed over by the admin; gridowl does not mail it.

### phase-8/06-installation-guide-gate — done (26b827f)
- What exists: `docs/install.md`, `scripts/guide_check.sh` (`--built`, `--browser`), `frontend/guide/first-offer.spec.ts`, `frontend/playwright.guide.ts`, `organizations link EMAIL`.
- Next step will use: `docs/install.md` sections 2 to 5 on the owner's server, section 9 for each connection.
- Run: `bash scripts/guide_check.sh --browser`
- Decision: D-088.
- Open/problem: the guide was walked on this machine and in CI, not yet on the owner's server.
