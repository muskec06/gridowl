# 04 — Auth and roles

**Goal:** Users sign in; pages and endpoints are protected; actions are logged.

**To do**
- Password hashing (argon2 or bcrypt, permissive license), login endpoint, http-only session cookie, logout, `GET /api/me`.
- Roles: admin, operator, viewer; dependency `require_role(...)`; every query is scoped to the user's organization.
- Seed command: first admin from environment variables (no default password in the repo).
- AuditLog written by a helper used for login and for every later write.
- Frontend: login page, route guard, user menu, organization name in the top bar, Settings → Users list (DataTable is not built yet: simple table).
- Tests: login ok/failed, role denied, organization scoping, audit row written.

**Done when:** check clean; Playwright: login → shell; pushed.

**Out of scope:** password reset e-mail, SSO, two-factor.
