# 02 — Database layer

**Goal:** Models, migrations and a test database fixture.

**To do**
- SQLAlchemy 2 (typed, `Mapped[]`), session dependency, `GRIDOWL_DATABASE_URL` (default SQLite file in `out/`, PostgreSQL in deployment, D-004).
- Alembic with one initial migration; `scripts/migrate.sh`.
- `core/models.py`: Organization (name, kind: supplier | generator | aggregator, active), User (email, name, password hash, role, organization, locale), AuditLog (who, when, action, object, before/after JSON).
- Base mixin: id, created_at, updated_at (UTC, timezone-aware).
- pytest fixture: fresh SQLite database per test, migrations applied.
- A test that migrations and models agree (autogenerate produces no diff).

**Done when:** tests green on SQLite; migration runs; check clean; pushed.

**Out of scope:** API endpoints, auth, meters.
