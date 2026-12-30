# EPİAŞ CAS (sign-in)

Source: public guide "CAS Rest" (epias.com.tr, wp-content/uploads/2025/11/cas-rest.pdf),
read 2026-12-30. Client `connectors/cas.py`, simulator `sim/cas/app.py`. The real
service has never been called.

- Market services: `https://cas.epias.com.tr/cas/v1/tickets`, test
  `https://testcas.epias.com.tr/cas/v1/tickets`. Transparency platform:
  `https://giris.epias.com.tr/cas/v1/tickets`. No slash and no `?format=text` at the end.
- TGT: `POST` with form fields `username`, `password`, `Accept: text/plain` → 201, body
  `TGT-…`. 400 fields missing or a slash at the end, 401 wrong user or password, 404 wrong
  address, 415 wrong method or content type, 500 unexpected.
- ST: `POST …/tickets/{TGT}` with form field `service` → 200, body `ST-…`. 404 the TGT is
  missing or not valid, 500 `service` is missing or something unexpected.
- The ticket stands in the address, so addresses must not be logged: `connectors/http.py`
  silences the log of the HTTP library, a test guards it.
- The Transparency platform takes the TGT itself (header `TGT`), the market services an ST per
  request (GÖP: header `gop-service-ticket`).

From the GÖP guide (epias-gop.md), for the market CAS:
- A TGT ends 45 minutes after its last use. CAS may block a user who makes one per request, and
  ends tickets of a user who has many. The Transparency guide gives its TGT two hours.
  `TicketStore` keeps to the stricter of both: 40 minutes unused, 115 minutes in all.
- An ST lives 30 seconds and is good for one service only. `service` for GÖP is
  `https://gop.epias.com.tr` (test `https://testgop.epias.com.tr`): the address without a path.
- The guides differ on the status of a new TGT (201 in the CAS guide, 200 in the older GÖP
  guide); the client expects 201.

One installation uses one CAS (`GRIDOWL_CAS_URL`); test and production do not mix.
