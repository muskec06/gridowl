# 04 — Role and security review

**Goal:** Everyone can do what the role allows and nothing else, and this is proven for every endpoint.
Read: core/auth.py, core/records.py.

**To do**
- Test over all routes: who may call it (none, viewer, operator, admin), and that records of another organization answer 404; a new route without an entry fails the test.
- Sign-in: limit on attempts, session length, sign-out everywhere, password change ends other sessions; security headers.
- Audit log page for admins with filter by person, record and time.
- Dependencies checked for known holes in CI.

**Done when:** check clean; route table complete; screenshots; pushed.

**Out of scope:** single sign-on, outside penetration test.
