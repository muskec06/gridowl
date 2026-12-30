# gridowl progress report — 2026-12-30 — phase 4 phase end

## Summary
Phase 4 is finished on demo data: a page check walks a plant's day from the prices and the income to
an outage, the plan and the KGÜP file. Prices come from a simulator of the Transparency platform;
the real one has not been called and needs an account.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 01-plant-pages | ab3428e | What each plant makes and whether that is normal |
| 02-availability | caeadd6 | Outages and the power that is left, hour by hour |
| 03-schedules | d704e7a | Generation plan with versions, approval and the KGÜP file |
| 04-market-data | 8980cd8 | PTF, SMF and system direction with every version |
| 05-market-page-gate | dedec4b | Market page, income of a plant, the walk through a plant's day |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Backend tests | 258 / green | 221 | green |
| Frontend tests | 59 / green | 55 | green |
| Page checks | 25 / green | 22 | green |

The walk found two faults, both repaired: links between the plant pages lost the chosen delivery
day, and stepped charts did not draw the last hour.

## New decisions
- D-047 to D-050 plant figures, outages, plans, KGÜP target; D-051 market values belong to nobody
  and keep versions; D-052 what the income estimate counts

## Risks and open points
- Direction words, paging and publication times of the Transparency platform are assumed → check
  with the first real account
- KGÜP and GÖP file layouts are assumed → the owner's empty templates
- Phase 5 writes to a market system → simulator first, `prepare` stays the default

## Next
- Phase 5: CAS sign-in, GÖP gateway with simulator, sending in `approve` mode, results
- Needed from the user: EPİAŞ account and permission for the real Transparency service, access to
  the GÖP test environment, the two templates, years of consumption, the mail server
