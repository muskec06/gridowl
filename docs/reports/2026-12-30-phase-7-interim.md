# gridowl progress report — 2026-12-30 — phase 7 interim

## Summary
Four of five steps of phase 7 are done on the simulator: approved meter data, its comparison with
the own readings, the imbalance of each day, and a monthly report that explains its difference to the
settlement. Main finding: the imbalance rule in force was found in the official text and is dated.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 7/01 EPYS gateway | e2d71c4 | approved meter data in every version, fetched daily |
| 7/02 OSOS against EPYS | 1697fb9 | meters and hours that differ from the own readings |
| 7/03 Imbalance | e3f0eb4 | MWh, TRY and cost against a perfect forecast, by hour, day and month |
| 7/04 Monthly report | e6b9e62 | one page and one Excel file; the difference to EPYS split into its parts |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 428 backend, 70 frontend, green | 377 / 62 | green |
| Forecast hourly MAPE on demo data (direct model) | 1.98 % on test days | see phase 6 report | see docs/forecasting.md |
| UI pages with screenshot check | 32 page tests, both themes | 29 | all |

## New decisions
- D-067…D-069: assumed EPYS fields, limits of a difference, news of a new version
- D-070…D-072: imbalance price rule and its sources, inputs, cost against a perfect forecast
- D-073, D-074: participant and unit in the report, parts of a difference

## Risks and open points
- The EPYS paths and fields are assumed → documentation or an account from the owner
- The highest day-ahead price is 7500 TRY/MWh from 2027-01-01 (decision 15201) → the owner changes it
  in the offer settings; without a market connection nothing here notices
- Bilateral contracts, intraday trades, balance group sharing and the KÜPST fee are not computed →
  the owner decides whether they are needed

## Next
- 7/05 invoice items and collateral, the phase 8 plan and the phase-end report
- Needed from the user: EPYS documentation or account; is the balance group shared with others?
