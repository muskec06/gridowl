# 05 — Jobs

**Goal:** Work runs on a schedule, is recorded and can be started or repeated by hand.

**To do**
- `jobs/`: Job (organization, kind, cron-like local time, enabled, parameters), JobRun (job, planned for, target day, started, finished, state, summary, log tail, started by).
- Registry: a module registers `kind → function(context)`; in-process scheduler thread, one run per job at a time, a run left open by a restart is closed as failed.
- First kinds: `meter-sync` (step 04) for the last days, `session-cleanup`.
- API and Jobs page: jobs with next and last run, run history with log, "Run now", "Backfill" for a day range; audit rows.
- Tests with an injected clock.

**Done when:** check clean; page check: run now → success row; pushed.

**Out of scope:** notifications, more than one server process.
