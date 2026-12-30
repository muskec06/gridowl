# Aril OSOS customer portal web service

Source: "Aril Müşteri Portali WebServis Entegrasyonu" (vendor guide, 6 pages).
Used by two distribution companies' OSOS portals for the generation plants.
Each portal has its own host and its own portal user.

- JSON REST. Auth with a JWT that expires 20 minutes after the last
  successful call.
- Token: `PUT http://<host>/aril-portalserver/customer-rest-api/generate-token`
  body `{"UserCode": "...", "Password": "..."}` (same as the portal login).
  201 = token in body, 400 = login failed, 500 = system error.
- Call: `POST http://<host>/aril-portalserver/customer-rest-api/proxy-aril/{ServiceName}`
  header `aril-service-token: <jwt>`. 200 ok, 400 bad service name,
  401 token invalid (get a new one), 403 no permission, 409 business error.

| Service | Input | Output (main fields) |
| --- | --- | --- |
| GetCustomerPortalSubscriptions | PageNumber, PageSize | ResultList[]: SubscriptionSerno, DefinitionType (2 subscriber, 11 lighting, 15 generation plant), IdentifierValue, Title, MeterSerial, Multiplier, LastEndexDate, LastProfileDate, InstalledPower |
| GetOwnerConsumptions | OwnerSerno, StartDate, EndDate (yyyyMMddHHmmss), IncludeLoadProfiles false, OwnerType, WithoutMultiplier false, MergeResult true | hourly rows: Pd time, Cn active withdrawal, Gn active supply, Ri/Rc and Rio/Rco reactive, Addcn/Addgn added by estimate or edit, ratios Rir/Rcr/Riro/Rcor, Ml multiplier, St status |
| GetCurrentEndexes | OwnerSerno, StartDate, EndDate, EndexDirection (0 withdrawal, 1 supply), DefinitionType | EndexDate, T1–T4, TSum, reactive, MaxDemand |
| GetEndOfMonthEndexes | same | + EndexYear, EndexMonth |

Mapping in gridowl: `St` and non-zero `Addcn`/`Addgn` → quality `estimated`;
`LastProfileDate` → late-data detection; reactive ratios → later reactive
warning. Units and the exact `St` values are to be confirmed with a recorded
sample when the owner provides access.
