# gridowl progress report — 2026-12-30 — phase 5 interim

## Summary
The day-ahead loop is closed on the simulator: sign-in, sending an approved offer after a typed
confirmation, reading it back, and the matching result beside offer, forecast and price. Main
finding: the market holds one offer per participant, so units are netted per legal entity.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 5/01 CAS sign-in | 9dc7abe | One sign-in for every EPİAŞ service, tickets kept in memory only |
| 5/02 GÖP gateway | 97e01fe | Client and simulator after the public guide; a write is never repeated |
| 5/03 Send offer | 7eb4df6 | Claim, typed total, read-back; an unknown outcome blocks until the market is read |
| 5/04 Results | 19e658f | Matched lots and TRY per hour in versions, differences marked |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 318 backend, 60 frontend, green | 258 backend, 59 frontend | green |
| Forecast hourly MAPE on demo data (direct model) | unchanged | see phase 4 report | see docs/forecasting.md |
| UI pages with screenshot check | all; 27 page checks | 25 | all |

## New decisions
- D-053…D-054: tickets in memory; requests that bind are sent once
- D-055…D-056: one net offer per participant; claim, typed total, read-back
- D-057…D-058: results in versions; migrations on SQLite with data

## Risks and open points
- Only simulators were used. Assumed: opening hours, limits in lots, status codes, sign of the
  matched volume (docs/integrations/epias-gop.md) → step 05 on EPİAŞ's test environment
- A migration failed on a database with data; found by the demo check, now a test
- The result page check in the browser uses a made answer, because the simulator closes days in
  real time; the way from job to page is covered by backend tests

## Next
- 5/05 test environment (needs the owner), otherwise phase 6 on simulators
- Needed from the user: EPİAŞ test account, permission to call the test hosts, a server whose IP
  EPİAŞ accepts; empty KGÜP and GÖP templates
