# gridowl progress report — 2026-12-31 — phase 8 interim

## Summary
gridowl can be installed on a server with one command, makes and restores encrypted backups, tells
when something stops, and proves for every endpoint who may use it. The access test found one real
fault (a change to an existing name ended in an unexpected error), which is corrected.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 8/01 Deployment package | ce2c4ae | image, Compose file, refused unsafe settings |
| 8/02 Backups and restore | 24bc31e | nightly sealed file, tried way back |
| 8/03 Monitoring | b03f54c | state page, trouble told, quiet log |
| 8/04 Role and security review | 7de2fc4 | access table, headers, passwords, audit log page |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 503 backend, 73 frontend, green | 439 / 72 | green |
| Endpoints with a proven access rule | all (104) | signed in or not only | all |
| Known holes in dependencies | 1 (not reachable, no fix yet) | not looked at | 0 |
| UI pages with screenshot check | 35 page tests, both themes | 33 | all |

## New decisions
- D-076 … D-085: Compose on one server, refused defaults, backup format and keeping, first
  organization runs the installation, what counts as trouble, access table, headers

## Risks and open points
- Backups are on the same server until the owner chooses a second place
- When the whole server is away nobody is told; that needs an outside service

## Next
- 8/05 second organization, 8/06 installation guide and gate
- Needed from the user: a server, a place for backup copies, EPYS/EPİAŞ/TPYS access
