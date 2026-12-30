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

**ASSUMED, not in the guide — check with the first real account:**
- A TGT of the market CAS lives two hours, as the Transparency guide says of its own; the
  client keeps it 115 minutes and signs in again when it is refused earlier.
- An ST opens one request, and soon ends; the simulator gives it a minute.
- What `service` must be for GÖP. The guide's example for the intraday market is the bare
  address `https://gip.epias.com.tr`.

One installation uses one CAS (`GRIDOWL_CAS_URL`); test and production do not mix.
