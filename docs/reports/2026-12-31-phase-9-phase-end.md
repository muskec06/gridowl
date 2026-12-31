# gridowl progress report — 2026-12-31 — phase 9 end

## Summary
Phase 9 is finished on simulators. The regulator's numbers can be kept up to date, the desk works
on a phone, KÜPST is computed, people sign in with a second factor, workbooks of other portals can
be read, and the offers really given can be held against gridowl's in money.

## Finished steps (since the interim report)
| Step | Commit | One sentence |
| --- | --- | --- |
| 9/05 Second factor | 75f2fc0 | authenticator app, recovery codes, a rule that two people approve |
| 9/06 Workbooks | c1a8acd | a layout is described once and then recognized by its headings |
| 9/07 Shadow run | see STATUS | the offer given and gridowl's against the same readings and prices |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 586 backend, green | 536 | green |
| Page tests in a browser | 47, green | 44 | all pages |
| Forecast hourly MAPE on demo data (direct model) | not measured again | 1.98 % | see docs/forecasting.md |

The demo comparison sets gridowl against "the same day last week" on made-up data; its result says
nothing about the own portfolio.

## New decisions
- D-096, D-097: second factor; who prepares does not approve
- D-098: a described layout is recognized, not chosen
- D-099: where no offer was approved, the last forecast before 12:30 stands in

## Risks and open points
- Whether gridowl is cheaper is not known until it runs on real readings, weather and prices
- Not tried: a real file of another portal, the QR code with a real phone, a real KÜPST invoice

## Next
- Phase 10, field readings against `sim/field`; 10/01 devices and intake
- Needed from the user: the list in docs/STATUS.md; own hourly data would make the comparison real
