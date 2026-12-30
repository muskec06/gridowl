# EPİAŞ EPYS (settlement) web service

Sources: EPYS pre-reconciliation service documentation
(epys-prp.epias.com.tr/pre-reconciliation/technical/tr/) and the EPYS
collateral module web-service document.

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
