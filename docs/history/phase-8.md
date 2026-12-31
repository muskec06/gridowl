# phase-8 — history

## Older handoff notes

### phase-8/02-backups — done (24bc31e)
- What exists: module `backup` (`vault` sealed stream, `service.create/check/restore/listed/late/thin_out`, `keeper.Keeper`, `python -m gridowl.backup`), `GRIDOWL_BACKUP_DIR` (compose: `GRIDOWL_BACKUP_PLACE`), `/api/backups`, `core.auth.HostUser` and `Me.host`, `Event.admins_only`, `events.of_installation`, Settings > System (`system/BackupCard`).
- Next step will use: `app.state.workers` (name → thread with `heart`), `app.state.keeper`, `events.of_installation`, the tab `system`.
- Run: `bash scripts/image_check.sh` (backup and restore on PostgreSQL)
- Decision: D-078, D-079, D-080.
- Open/problem: where copies outside the server are kept is the owner's decision; the tests of the way back need GRIDOWL_TEST_POSTGRES_URL (CI has it).

