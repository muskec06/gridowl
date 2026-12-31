# gridowl progress report — 2026-12-31 — phase 7 phase end

## Summary
Phase 7 is finished on the simulator: a month goes from readings and matching results to imbalance,
report, settlement, invoice and due date without leaving the app, and the invoice's items equal the
report's sums in a test. Nothing was read from the real EPYS; its fields are assumed.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 7/01–7/04 | e2d71c4 … e6b9e62 | see the interim report |
| 7/05 Invoice items and collateral | a3236ab | invoices with items, due dates and collateral; told in time |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 439 backend, 72 frontend, green | 428 / 70 | green |
| Forecast hourly MAPE on demo data (direct model) | 1.98 % on test days | 1.98 % | see docs/forecasting.md |
| UI pages with screenshot check | 33 page tests, both themes | 32 | all |

## New decisions
- D-075: due dates and deadlines are read from EPYS, never computed

## Risks and open points
- EPYS paths and fields are assumed → documentation or an account from the owner
- Phases 5 and 6 still wait for test accounts and a server whose IP both markets accept
- Bilateral, intraday, balance group sharing and KÜPST are not in the imbalance → the owner decides

## Next
- Phase 8: deployment package, backups, monitoring, role review, second organization, guide
- Needed from the user: EPYS access, a server (cost), where backup copies outside it are kept
