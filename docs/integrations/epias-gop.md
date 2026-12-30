# EPİAŞ day-ahead market (GÖP) REST service

Source: service documentation of the test environment
(testgop.epias.com.tr/gop-servis/technical/tr/). The production
documentation page was not reachable when this note was written; confirm
differences before going live.

- Base path `/gop-servis/rest`, all calls POST with JSON.
- Auth: EPİAŞ CAS. Get a TGT from `cas.epias.com.tr/cas/v1/tickets`
  (test: `testcas.epias.com.tr`), then a service ticket (ST) per request,
  sent in header `gop-service-ticket`. Reuse the TGT; do not create one per
  request. The same CAS module serves EPYS and Transparency.

| Endpoint | Use |
| --- | --- |
| /offer/create/hourly, /offer/create/block, /offer/create/flexible | save an offer (new version) |
| /offer/list/hourly, /offer/list/history/hourly | current offer and version history |
| /offer/delete/hourly | delete |
| /offer/validatedeliveryday, /gate/operation/active | is the delivery day open |
| /offer/offerresult, /market/finalresults | matching results, regional results (PTF) |
| /minmaxprice/list/effective | minimum and maximum price for a day |
| /tradinglimits/list, /tradinglimits/detail/list | trading limits |
| /offer/advance, /operationhistory/list | advance payments, operation history |
| /contract/*, /tradeIncrease/*, /objection/*, /collateral/organization | later phases |

Hourly offer request: `OfferRequest{deliveryDay, regionCode, currencyCode,
offerType: HOURLY|BLOCK|FLEXIBLE, offerDetails[]}`,
`OfferDetail{startPeriod, endPeriod, duration, offerPrices[]}`,
`OfferPrice{index, price, amount}`.

Business rules seen on the portal:
- A supplier's consumption offer is price-independent: the same lot
  quantity at the minimum and the maximum price level.
- Quantities are in lots (0.1 MWh), purchase positive.
- Every save creates a new version; older versions are cancelled
  automatically. Offers for a delivery day are entered and updated on the
  days before it.
- Purchase offers are checked against the user's trading limit.
- Region TR1, currency TRY.

Excel for the hourly-offer screen — **ASSUMED layout**, no template seen yet
(`offers/files.py`, `hourly_offer`): one sheet, header row, then 24 rows with
delivery day (YYYY-MM-DD), hour (`00:00-01:00`), price 1, quantity 1, price 2,
quantity 2. The quantity in lots is the same at both prices; purchase
positive, sale negative.

gridowl: `OfferGateway` with modes prepare / approve / auto; validate
against min/max price and trading limit before sending; store the request,
the response and the version.
