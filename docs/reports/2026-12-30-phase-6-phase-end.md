# gridowl progress report — 2026-12-30 — phase 6 phase end

## Summary
Schedules, availability, its changes during the day and instructions run against a simulated TPYS.
The gate on TEİAŞ's test system is open: it needs the owner's access. The biggest uncertainty is
the message format, which is assumed.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 6/01–6/03 | f4e821c, 5023aa7, d3dbd0c, d7ce1e6 | see the interim report of the same day |
| 6/04 Instructions | 6ecd9a8 | YAL and YAT beside the plan; SMF of TPYS held against Transparency |
| 6/05 Gate | 1e07957 | Partial: phase 7 planned, the test system waits for access |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 377 backend, 62 frontend, green | 362 backend, 62 frontend | green |
| Forecast hourly MAPE on demo data (direct model) | unchanged | see phase 4 report | see docs/forecasting.md |
| Improvement over naive lag-48 | unchanged | see phase 4 report | >= 35 % |
| UI pages with screenshot check | all; 29 page checks | 28 | all |

## New decisions
- D-064: instructions in versions, for the participant that acts for the unit
- D-065: Transparency stays the source of SMF; TPYS is only held against it

## Risks and open points
- XML names, answers and rules of TPYS are assumed → guide TPYS-0014 or the WSDL from the owner
- Phases 5 and 6 were never tried on a real system → both gates before any live use
- Fixed: the weather archive failed between 00:00 and 03:00 local time (found by the demo check)

## Next
- 7/01 EPYS gateway on a simulator, 7/02 comparison with OSOS, 7/03 imbalance
- Needed from the user: TEİAŞ guide or WSDL, test accounts of EPİAŞ and TPYS, a server whose IP
  both accept, empty KGÜP and GÖP templates
