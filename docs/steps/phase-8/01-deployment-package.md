# 01 — Deployment package

**Goal:** One command starts gridowl with PostgreSQL on a server, without the simulators.
Read: docs/PROJECT.md section 4, docs/licenses.md.

**To do**
- Image with backend and built frontend, not run as root; Compose file with the app, PostgreSQL and volumes; migrations run before the app starts.
- Production settings: a missing or weak secret, a simulator address or an open cookie stops the start with a clear message; HTTPS is ended in front of the app, forwarded headers only from there.
- Health endpoint says whether the database and the scheduler live; used by Compose.
- A check in CI builds the image and asks its health.

**Done when:** check clean; image built and asked in CI; tests for the refused settings; pushed.

**Out of scope:** choosing or paying for a server (owner); certificates of a real domain.
