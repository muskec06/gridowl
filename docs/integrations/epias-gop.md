# EPİAŞ day-ahead market (GÖP) REST service

Source: service documentation of the test environment
(testgop.epias.com.tr/gop-servis/technical/tr/). The production
documentation page was not reachable when this note was written; confirm
differences before going live.

- Base path `/gop-servis/rest`, all calls POST with JSON.
- Auth: EPİAŞ CAS (epias-cas.md); a service ticket (ST) per request in the header
  `gop-service-ticket`.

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

Frame of every call (guide section 6.3): `{"header": [{"key", "value"}…], "body": {…}}` with
`transactionId` (UUID; EPİAŞ asks for it when something went wrong), `application`, `language`.
Answer: `resultCode` ("0" is success), `resultDescription`, `resultType` SUCCESS, BUSINESSERROR
(a rule said no), SYSTEMERROR or SECURITYERROR, and `body`. Dates `2018-10-29T00:00:00.000+0300`.

| Call | Body | Answer body |
| --- | --- | --- |
| offer/validatedeliveryday | deliveryDay | true or false |
| minmaxprice/list/effective | effectiveDate | minimumPrice, maximumPrice, startDate, endDate |
| tradinglimits/list | deliveryDay, regionCode, eic (optional) | tradingLimits[]: also of days before; validTotalBuyAmount, validTotalSellAmount |
| offer/list/hourly | start, end, offerType, regionCode, version (null: the active one) | offers[] |
| offer/list/history/hourly | deliveryDay, offerType, regionCode | offers[] |
| offer/create/hourly | deliveryDay, regionCode, currencyCode, offerType HOURLY, offerDetails[] | offers[] with the new offerVersion |
| offer/offerresult | deliveryDay, region | optimizationSummaryByOrganizations[]: period, duration, offerType, volume, marketTradePrice, offerDetailResponses[] |

`offerDetails[]`: startPeriod, duration, endPeriod, `offerPrices[]` (index, price, amount). The
prices must include the minimum and the maximum of the day.

**An offer belongs to the participant, not to a settlement unit:** a new one takes the place of
the former for the whole day. With several units their quantities must go out as one offer.

**ASSUMED — check in the test environment:** status 401 for a refused ticket; trading limits are
lots per day; the day closes at 12:30 local the day before and opens 14 days ahead; quantities
may not rise with the price; several units of a participant are netted into one offer; results come
out at 13:30 the day before, `volume` has the sign of the offer, an empty list means no result yet.

The guide's example of offerresult has whole volumes that lie on the straight line between two price
points, cut to a whole lot. Rows of block and flexible offers are left out by the client.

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
