# 03 — Send an approved offer

**Goal:** A person sends the approved offer from gridowl and sees that the market has the same numbers.
Read: docs/ui.md (Offers), CLAUDE.md (Scope guard).

**To do**
- Mode of the connection, set by an admin: `prepare` (default) or `approve`; `auto` is not offered.
- Send: only the approved version, only while the day is open, after a dialog with day, total, prices and a typed confirmation; request, answer and person in the audit log.
- One offer per participant and day (docs/integrations/epias-gop.md): when more than one unit has an approved offer for the day, they go out as one, purchases minus sales; the dialog shows both. Nothing is sent while a unit of the connection is not approved without a word about it.
- After sending, read the offer back and compare hour by hour. After an unknown outcome read first, never send again blindly.
- Today: the offer step is done when the market has the approved version; notification when sending failed.

**Done when:** check clean; tests for a double click, a lost answer, a closed day and a viewer; page check; pushed.

**Out of scope:** `auto`, deletion of an offer, the real service.
