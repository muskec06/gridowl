# 01 — CAS sign-in

**Goal:** One module signs in to EPİAŞ for every service that needs it.
Read: docs/integrations/epias-gop.md (Auth), docs/integrations/epias-transparency.md (Sign-in).

**To do**
- `connectors/cas.py`: get a TGT, keep it for its lifetime, get a service ticket per request; the Transparency client uses it instead of its own sign-in.
- Accounts of kind GÖP in the connector accounts, password encrypted as for the portals; the test of a connection signs in and does nothing else.
- Simulator `sim/cas`, shared by the simulators that need tickets.

**Done when:** check clean; tests for an expired TGT, a refused password and a ticket used twice; no ticket or password in any log; pushed.

**Out of scope:** offers, the real service.
