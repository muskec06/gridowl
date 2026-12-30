# EPİAŞ Transparency platform (published market data)

Source: public guide of the electricity service,
seffaflik.epias.com.tr/electricity-service/technical/en/index.html, read
2026-12-30. Client `connectors/transparency.py`, simulator
`sim/transparency/app.py`. The real service has never been called.

- Base path `https://seffaflik.epias.com.tr/electricity-service`, JSON.
- Sign-in: `POST https://giris.epias.com.tr/cas/v1/tickets` (test
  `giris-prp.epias.com.tr`), form fields `username`, `password`,
  `Accept: text/plain` → 201 with `TGT-…` as text. Valid for 2 hours for
  every service; sent in the header `TGT`.
- Dates in requests and answers: `2023-01-01T00:00:00+03:00`.
- 200, 400 (bad request), 500; no body is documented for errors.

| Path under `/v1/markets` (POST) | Request | Row in `items` |
| --- | --- | --- |
| dam/data/mcp (PTF) | startDate, endDate | date, hour, price, priceEur, priceUsd |
| dam/data/interim-mcp (PTF while objections are open) | startDate | date, hour, marketTradePrice |
| bpm/data/system-marginal-price (SMF) | startDate, endDate | date, hour, systemMarginalPrice |
| bpm/data/system-direction | startDate, endDate | date, hour, systemDirection, smpDirectionId |

`page` (number, size, total) may be sent; answers carry it too. SMF and the
direction are "derived from the preceding 4 hours' instructions".

**ASSUMED, not in the guide — check with the first real account:**
- Without `page` every row of the range comes; the client refuses an answer
  whose `page.total` is larger than its rows. Ranges are asked in 31 days.
- `endDate` is the last hour wanted. Hours not published yet are left out.
- `date` holds the hour; where it holds only the day, `hour` ("HH:MM")
  decides.
- Words for the direction as in the platform's reports: Enerji Açığı,
  Dengede, Enerji Fazlası. An unknown word is an error, never a guess.
- Publication times in the simulator: provisional PTF 13:30, final 14:00 the
  day before; SMF 4 hours after the hour. The jobs ask more often than that.
- An expired ticket gives 401 or a redirect; the client signs in again once.

To use the real service the owner sets `GRIDOWL_TRANSPARENCY_URL`,
`_TICKET_URL`, `_USER`, `_PASSWORD` and adds both hosts to
`GRIDOWL_CONNECTOR_HOSTS`.
