# 02 — Backups and restore

**Goal:** A lost server costs at most one day of data, and the way back is tried, not believed.
Read: handoff of 01.

**To do**
- Nightly dump of the database and the models, encrypted with a key that is not on the disk beside it; old ones are thinned out (days, weeks, months).
- Restore into an empty database with one command; a test restores a dump and compares counts and the newest rows.
- The last good backup is seen in the app; its absence is told to admins.

**Done when:** check clean; backup and restore tried on PostgreSQL; pushed.

**Out of scope:** where copies outside the server are kept (owner decides; cost).
