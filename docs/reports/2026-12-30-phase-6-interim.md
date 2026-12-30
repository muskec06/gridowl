# gridowl progress report — 2026-12-30 — phase 6 interim

## Summary
KGÜP and EAK go to a simulated TPYS after a typed confirmation and are read back; during the day an
outage leads to a justified EAK update. Main finding: no public copy of TEİAŞ's guide exists, so
the XML element names are assumed.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 6/01 TPYS gateway | f4e821c | SOAP and REST client with a simulator that keeps the windows of the day |
| 6/02a Send a schedule: backend | 5023aa7 | One way of sending for offers, KGÜP and EAK (`connectors/outbox.py`) |
| 6/02b Send a schedule: page | d3dbd0c | Card and dialog on the plan and offers pages, step of the day, notification |
| 6/03 Availability that changes | d7ce1e6 | An outage after the EAK is noticed; update with reason and explanation |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 362 backend, 62 frontend, green | 318 backend, 60 frontend | green |
| Forecast hourly MAPE on demo data (direct model) | unchanged | see phase 4 report | see docs/forecasting.md |
| UI pages with screenshot check | all; 28 page checks | 27 | all |

## New decisions
- D-059…D-061: assumed XML in one file; one claim per unit and notice; a person names the reason
- D-062…D-063: only hours to come change; an EAK below the KGÜP is a warning

## Risks and open points
- Element names, namespace, answers and the rules of setGerekceliEak are assumed
  (docs/integrations/tpys-dgp.md) → the guide TPYS-0014 or the WSDL from the owner, then step 05
- The page check uses made answers, because the simulator keeps real windows; the way through the
  API is covered by backend tests

## Next
- 6/04 instructions and system state, on the simulator
- Needed from the user: TEİAŞ guide or WSDL, a TPYS web-service user, a server with a registered IP;
  still open: EPİAŞ test account, empty KGÜP and GÖP templates
