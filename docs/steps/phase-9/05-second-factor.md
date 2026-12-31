# 05 — Second factor at sign-in

**Goal:** A stolen password is not enough to send an offer.
Read: `core/auth.py`, `core/people.py`, D-084, D-086.

**To do**
- Codes of an authenticator app (RFC 6238) with recovery codes; the secret is stored encrypted; attempts are limited like sign-ins.
- Every person can switch it on; an admin can require it of all; who has none is led to it at the next sign-in. Command on the server when the only admin lost the phone.
- Setting of an organization: whoever made or changed an offer does not approve it. Default off (small teams).

**Done when:** check clean; tests; screenshots in both themes; pushed.

**Out of scope:** SMS, passkeys, sign-in with other services.
