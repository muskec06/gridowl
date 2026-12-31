# 03 — Monitoring

**Goal:** Someone knows when gridowl itself does not work.
Read: docs/ui.md (Jobs), notify/events.py.

**To do**
- Page for admins: version, database, scheduler, disk, last backup, connections, oldest data per source.
- Told when a job that should have run did not, when a source is silent for too long, and when the disk gets full.
- Logs as lines with request id, without secrets, personal data or prices; size is limited.

**Done when:** check clean; tests with a stopped scheduler and a silent source; screenshots in both themes; pushed.

**Out of scope:** outside monitoring services (cost).
