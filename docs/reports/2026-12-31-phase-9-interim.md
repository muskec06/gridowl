# gridowl progress report — 2026-12-31 — phase 9 interim

## Summary
Four of seven steps are finished. The regulator's numbers have a table of their own, dates and
signs read the way people write them, the desk works on a phone, and the charge for leaving the
schedule (KÜPST) is computed from the official text. Everything still runs on simulators.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 9/01 Market rules | 316e89b | price limits and coefficients with their first day and source |
| 9/02 Dates, signs, menu | d3cd9e4 | own date field, words instead of signs, grouped menu |
| 9/03 Phone | a4bfa16 | no page wider than 390 px, approval and sending by thumb, installable |
| 9/04 KÜPST | see STATUS | per unit and hour, in the month, beside the invoice, told the day after |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 536 backend, 96 frontend, green | 510 / 73 | green |
| Page tests in a browser | 44, green | 36 | all pages |
| Forecast hourly MAPE on demo data (direct model) | not measured again | 1.98 % | see docs/forecasting.md |

## New decisions
- D-091: offers take the market's price limits; nobody types them
- D-092: field meters (phase 10) on a simulator only until there is a device
- D-093, D-094: own date field; words instead of signs
- D-095: KÜPST by decision 14907, beside the totals and not in them

## Risks and open points
- The item of KÜPST on a real invoice is found by its name → an EPYS account or a sample invoice
- 0.30 tolerance is that of an ordinary supplier; an incumbent one has 0.75 → owner says which
- Secondary reserve is not known here, so plants that sell it get a wrong KÜPST
- The phone view was measured in Chromium, not on a device

## Next
- 9/05 second factor, 9/06 import mapping, 9/07 shadow run (gate), then phase 10
- Needed from the user: the list in docs/STATUS.md; nothing blocks the next steps
