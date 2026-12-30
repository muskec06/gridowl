# gridowl progress report — 2026-12-30 — phase 3 interim

## Summary
The supplier's day can be worked through in the app: forecast, offer in lots, correction,
approval, file for the market screen, and a Today page that shows what is due. Nothing is sent
to a market system. The file layouts are assumed until the owner's empty templates are seen.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 01-offer-model | 8a2db59 | Versioned offers with checks; a person approves |
| 02-offer-grid | 1e69914 | Hour grid with keyboard and paste, version comparison |
| 03-exports | 02a2f79 | Hourly offer (Excel) and KGÜP (CSV) from the approved version, with an audit row |
| 04-today | 8ecce2d | Five steps per unit with target times, yesterday's error, late meters, failed jobs |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Backend tests | 209 / green | 193 | green |
| Frontend tests | 54 / green | 43 | green |
| Page checks | 20 / green | 17 | green |

## New decisions
- D-041 offers and rounding; D-042 corrections are new versions
- D-043 assumed file layouts; D-044 steps and target times of the daily loop

## Risks and open points
- A market screen may refuse the files as long as the layouts are assumed → templates
- Whether a consumption unit is notified with the KGÜP file is not confirmed
- Unsaved edits in the offer grid are lost when the day or page changes

## Next
- 05 notifications (on the mail simulator), 06 gate of the phase
- Needed from the user: empty templates of the hourly-offer and KGÜP screens; later the mail server
