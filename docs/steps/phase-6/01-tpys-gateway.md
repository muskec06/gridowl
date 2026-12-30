# 01 — TPYS schedule gateway and simulator

**Goal:** gridowl can write and read KGÜP and EAK on a simulated TPYS.
Read: docs/integrations/tpys-dgp.md, D-054.

**To do**
- `connectors/tpys.py` implements `ScheduleGateway`: send a KGÜP (SOAP), read the stored one, send an EAK (REST), read it; user name and password as headers; account kind `tpys`.
- XML with the standard library only; answers are untrusted input: no external entities, a size limit.
- Simulator `sim/tpys`: windows of the day, 24 periods, four quarter hours for a jump of more than 200 MW, refusals, a lost answer.
- A write is sent once (`http.send_once`); the unit has both an EIC and a numeric id.

**Done when:** check clean; contract tests; pushed.

**Out of scope:** app button, regulation offers, instructions, the real service.
