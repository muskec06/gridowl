# TEİAŞ TPYS — balancing market (DGP) web service

Source: TEİAŞ "DGP Web Servis Kullanım Kılavuzu", document TPYS-0014 v2.0,
and the web-service catalogue inside TPYS.

Access: only the organization's TPYS admin can request a web-service user
(Admin user management → web-service user request); the password arrives by
e-mail. Server IPs are registered, at most 20 per organization. The web
service is reachable only from registered IPs.

- SOAP live `https://ws.teias.gov.tr/apigateway/prod/dgp` (`?wsdl`),
  SOAP test `https://ws.teias.gov.tr/apigateway/dgptest`.
- REST live `https://ws.teias.gov.tr/apigateway/prod/dgprest/DgpServiceRest/`,
  REST test `https://ws.teias.gov.tr/apigateway/test/dgprest/DgpServiceRest/`.
- Auth: `username` and `password` sent as two HTTP headers (the guide's text
  says "basic authentication"; confirm on the test system).
- Windows on the day before delivery: EAK 09:00–15:30, KGÜP 14:00–15:30.
- Participant = EIC "X" code, settlement unit (UEVÇB) = EIC "W" code in SOAP
  messages; REST methods use the numeric `uevcbId`. Keep both.
- Receiver `10X1001A1001A56W`, domain `10YTR-1001A0006O`, coding scheme A01.
- `DocumentIdentification`: 35 characters = sender EIC (16) +
  `0000000000000001` + `001`. `DocumentVersion` "1".
- Time interval `YYYY-MM-DDTHH:MMZ/YYYY-MM-DDTHH:MMZ`, whole day
  `T00:00Z/T23:59Z`; a message must cover at least the whole next day;
  past days are rejected.

| Method | Type | Use | Key fields |
| --- | --- | --- | --- |
| setDGPKesinGunlukUretimPlan | SOAP | KGÜP | DocumentType A14, ProcessType A01; sender/subject role: generator A06, wholesale A01, retail A02; BusinessType A01 production, A04 consumption (counted as negative); product 8716867000030; unit MAW; 24 periods per unit |
| setEak | REST POST | EAK + reasons for shortfall | list of {uevcbId, gecerlilikDt yyyy-MM-dd, eakDetays[{saat, miktar, kaynakYetersizligi, iklim, icTuketim, mucbir, dissal, guvenlik}]}; response {status, errorCode, cause} |
| setGerekceliEak | REST POST | justified EAK update | as setEak + aciklama |
| setDGPTeklif | SOAP | up/down regulation offers | later |
| getKgupOrg, getEakOrg | SOAP | read back stored KGÜP / EAK per unit and hour | verification after sending |
| getTalimat, getDGPTalimat | SOAP | instructions (YAL/YAT) | getTalimat is read by the job `operator-data` |
| getSmf | SOAP | hourly SMF and system state (1 deficit, 2 balanced, 3 surplus) | imbalance view |
| getArizaBakimBildirim | SOAP | outages and maintenance | later |

KGÜP rule: if an hour's value exceeds the previous hour by more than 200 MW
that period carries four PT15M intervals, otherwise one PT1H interval with
Pos 1. Values are average power (MW), not energy.

Validation shown on the entry screen: per hour KGÜP + YAL offer + PFK + SFK
≤ EAK and MKÜD + YAT offer + PFK + SFK ≤ KGÜP.

Fallback without web service: the entry screen accepts CSV upload
(templates EAK.csv, KGUP.csv); gridowl produces these in `prepare` mode.
KGÜP — **ASSUMED layout**, no template seen yet (`schedule` in
`connectors/tpys_files.py`): UTF-8 with byte order mark, `;`, decimal comma, header row, then
24 rows with date (DD.MM.YYYY), hour (`00:00-01:00`), EIC of the unit, mean
power in MW; production positive, consumption negative (docs/PROJECT.md,
section 2; a supplier notifies its consumption too, until 15:30).

Error codes are not documented; collect them on the test system.

## Client and simulator (phase 6)
`connectors/tpys.py` (`TpysClient`), XML in `connectors/tpys_xml.py`, simulator `sim/tpys`. No public
copy of the guide was found (searched 2026-12-30), so these are **ASSUMED** until the WSDL is seen:
- SOAP 1.1 envelope, service namespace, `SOAPAction` = method; the day of a query as `tarih`.
- Element names after ENTSO-E's planned resource schedule (values in the attribute `v`); receiver
  role A04; a read answers with the same series as a KGÜP message.
- Time intervals are local clock times although they end in Z.
- KGÜP has one TimeSeries per unit and one Period per hour; quarter hours carry the hour's mean.
- "Exceeds the previous hour" compares amounts, so also for a consumption unit.
- A SOAP write answers {status, errorCode, cause} like the REST one; status SUCCESS or ERROR.
- `saat` 0–23; the reasons are MW, and with `miktar` they add up to the installed power.
- A KGÜP takes the place of the stored one of its units only; a KGÜP above the EAK is refused.
- `setGerekceliEak`: open from 15:30 the day before until the day ends; only for a stored EAK, with
  `aciklama` beside `eakDetays`, and only hours that have not begun may change.
- `getTalimat` answers with `talimat` rows (`talimatNo`, `uevcb` EIC, `tip` YAL or YAT, `baslangic`,
  `bitis` as local time, `miktar` MW as the change) that begin on the day; what differs between it
  and `getDGPTalimat` is unknown. `getSmf` answers with `smf` rows (`saat` 0–23, `fiyat`, `durum`).
- The REST address follows from the SOAP address (`rest_url`), so a connection holds one address.

An answer to a write that is neither SUCCESS nor ERROR counts as unknown: read before sending again.
