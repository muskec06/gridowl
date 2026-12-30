# gridowl progress report — 2026-12-30 — phase 3 phase end

## Summary
Phase 3 is finished on demo data: a page check walks one supplier's day from meter files to the
offer file by clicking only. Nothing is sent to a market system. The two file layouts are assumed,
and the forecast has not yet seen the owner's own consumption.

## Finished steps (since the interim report)
| Step | Commit | One sentence |
| --- | --- | --- |
| 05-notifications | 1fc01fe | List in the top bar and mail in the reader's language, once per day and matter |
| 06-supplier-loop-gate | cd1668c | The whole loop as a page check; typed offer values are no longer lost |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Backend tests | 221 / green | 209 | green |
| Frontend tests | 55 / green | 54 | green |
| Page checks | 22 / green | 20 | green |
| Daily loop, clicked by the page check | 6 s | – | – |

The six seconds are the waiting time of the app; a person needs longer to look and decide.

## New decisions
- D-045 how notifications are found and what mail may say; D-046 unsaved edits, KGÜP step in phase 4

## Risks and open points
- Assumed layouts may be refused by the market screens → the owner's empty templates
- Encrypted mail connections are untested → try with the owner's server before use
- Religious holidays after 2027 are not built in → added when published

## Next
- Phase 4: plant pages, availability, schedules with the KGÜP step, market data, market page
- Needed from the user: the two templates; years of consumption in data/private; the mail server
