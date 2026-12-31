# EPİAŞ EPYS (settlement) web service

Sources: EPYS pre-reconciliation service documentation
(epys-prp.epias.com.tr/pre-reconciliation/technical/tr/) and the EPYS
collateral module web-service document.

The first page answered 404 on 2026-12-30 and no other public copy was found.

- Auth: CAS TGT sent in header `TGT` (valid 45 minutes idle, 8 hours max),
  same CAS as GÖP.
- Read only in gridowl.
- Data is versioned: invoice period, version period, retroactive (GDDK)
  records. Store all versions; reports use the latest.
- Large exports are queued and downloaded later (export operations).

| Area | Use in gridowl | Phase |
| --- | --- | --- |
| Registration: plants, settlement units (UEVÇB), meters | master-data sync | 7 (manual entry before) |
| Approved meter data (supply, withdrawal, with losses; read / unread meters) | monthly OSOS vs approved comparison | 7 |
| UEVÇB data (UEVM, UEÇM) | imbalance input | 7 |
| DGP: KGÜP and EAK listing, instructions, KÜPST | verify what TPYS forwarded | 7 |
| Imbalance, GÖP, bilateral settlement detail | actual imbalance cost | 7 |
| Settlement notification, invoice items, collateral | monthly report, alerts | 7 |

## Client and simulator (phase 7)
`connectors/epys.py` (`SettlementSource`), `sim/epys/app.py`. ASSUMED until the documentation or an
account is there:
- `POST v1/settlement/versions`, `v1/metering/meters`, `v1/metering/approved-readings`, TGT in the
  header, months as the local start of their first day.
- Answers `{items, page: {number, size, total}}`; energy in MWh as measured and with losses.
- `POST v1/settlement/imbalance-details`: hourly `dayAheadQuantity`, `dayAheadAmount`,
  `meteredQuantity`, `imbalanceQuantity`, `imbalanceAmount` of the participant; purchase, supply and
  money to receive are positive.
- `POST v1/invoice/invoices` (`startDate`, `endDate` of issue): number, period, version, issue and
  due date, `paid`, items with code, name, amount and VAT; a correction holds only what it changed.
- `POST v1/collateral/status`: `required`, `posted`, `completeBy`. The due date and the deadline are
  read, never computed. The simulator's dates, fee and collateral are made up.
- `publishedAt` changes when a version is published again; a version after its period is a
  retroactive correction (GDDK).
- The user sees the meters of one participant; the export queue for large answers is not used.

## Imbalance rule (looked up 2026-12-30)
Regulation "Elektrik Piyasası Dengeleme ve Uzlaştırma Yönetmeliği" (DUY). `settlement/imbalance.py`
and `imbalance_price.py`; the numbers with their days are in `market/parameters.py`.
- Energy (article 111, Official Gazette 33451, 2026-12-05): supply − withdrawal, both with losses,
  + bilateral, intraday and futures quantities + day-ahead purchase − sale + instructed decrease −
  instructed increase, per hour and balance responsible party.
- Price (article 110, Official Gazette 33122, 2025-12-29, from 2026-01-01):
  shortage pays max(V, PTF, SMF) × (1 + k), at the price limit (AFL) AFL × 1.05 × (1 + k);
  surplus gets min(PTF, SMF) × (1 − l), or pays B × (1 + l) when min(PTF, SMF) < V.
- k and l (board decision 14030): 0.06 for the side that worsens the state of the system, else 0.03;
  balanced: both 0.03.
- V 150 TRY/MWh, from the invoice period 2026-11 on 100 (decision 14911); B 100 (start value).
- AFL 4500 from 2026-04-04 (14459); from 2027-01-01 7500 day-ahead and 6000 balancing (15201).
  3400 before it, from press reports only.
- ASSUMED: at two different limits the day-ahead one is meant; every instruction was carried out.
- Not computed: bilateral contracts, intraday trades, sharing inside a balance group (article 111/5,
  limit 4.9 % from 2027-01-01), the fee for leaving the schedule (KÜPST; decision 14907, for
  consumption units of suppliers from 2027-01-01 according to press reports).
