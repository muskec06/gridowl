# gridowl progress report — 2026-12-31 — phase 8 phase end

## Summary
Phase 8 is finished, and with it every planned phase. A server is set up by the guide alone: its
commands are run as they stand by a script, up to the first offer file in a browser behind HTTPS,
a backup put back and an update with its way back. Everything still runs on simulators.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 8/01–8/04 | ce2c4ae … 7de2fc4 | see the interim report |
| 8/05 Second organization | 2d159d2 | made by command, people invited by link, fair job order |
| 8/06 Installation guide (gate) | 26b827f | guide that is checked by running it |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 510 backend, 73 frontend, green | 503 / 73 | green |
| Forecast hourly MAPE on demo data (direct model) | 1.98 % on test days | 1.98 % | see docs/forecasting.md |
| UI pages with screenshot check | 36 page tests, both themes | 35 | all |
| Installation guide, all commands | walked through | none | walked through |

## New decisions
- D-086, D-087: passwords only by link; one organization never takes all workers
- D-088: the guide's commands are run in CI

## Open for real use
- Gates 5/05 and 6/05: EPİAŞ and TPYS test accounts, permission to call the test hosts, a server
- EPYS fields and the GÖP and KGÜP file layouts are assumed → documents or an account
- Open-Meteo is for non-commercial use; font and base image licenses before a customer gets it
- Price limits change with the market's rules: the lowest and highest price are set by a person

## Next
- The owner chooses: test systems, or a new phase (balance group, intraday and bilateral trades,
  second factor at sign-in, invitations by mail)
