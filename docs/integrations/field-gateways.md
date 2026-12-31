# Field gateways: meters and energy analysers read on site

Looked up 2026-12-31 on public pages. Nothing was tried on a device yet.

## What it is for

| Use | Gain | Limit |
| --- | --- | --- |
| Fresh consumption before the offer | OSOS has some meters late; the forecast then works with the previous day's hours | settlement stays with OSOS and EPYS |
| Plant supervision | standstill is seen in minutes, not the next day | reading only, nothing is switched |
| Check of the settlement meter | a wrong multiplier or a stuck meter shows | needs an analyser or the meter's own port |
| Reactive energy | the month's share against the limit before the invoice | the limits depend on the connection |

## Path

meter or analyser —RS-485/Ethernet→ gateway —HTTPS, outgoing only→ gridowl `/api/field`

- The gateway calls gridowl. No port is opened at the site; no VPN and no fixed IP is needed.
- HTTPS first: gridowl has it already, and both makers can send it (InHand by a Python script,
  to be proven in step 4). MQTT needs a broker as a further part to run; its licence would have
  to be asked for. It is added only if a device cannot do without.
- Every device has a key of its own, which can be withdrawn, and may only write its own values.
- Values are taken as **counters** (kWh since installation), not as power. After an outage the
  difference is still right, and only its split over the hours is estimated.
- A batch may come twice or late: (device, value, time) decides, not the order of arrival.
- The gateway stamps the time in UTC. A clock that is off by more than a minute is refused as a
  source of hours and shown.

## Message (`POST /api/field/v1/readings`, since phase 10 step 1)

```
Authorization: Bearer gwf_...
{"sent_at": "2026-12-31T15:30:02Z",
 "readings": [{"at": "2026-12-31T15:30:00Z", "values": {"m1.kwh": 72833.1, "m1.kw": null}}]}
```

- `sent_at` is the gateway's clock at **this attempt**, set anew when a kept batch is sent again;
  the difference to the server's time tells whether the clock is right (limit one minute).
- `at` with its time zone; `values` by any name of the device (64 signs). `null`: not read.
- Limits: 1000 readings, 20 000 values and 1 MB for a batch; 120 batches a minute; 200 names.
- Answer 200 with `stored`, `known` (sent before) and `refused` by reason: `no_value`, `future`,
  `too_old` (raw values live 90 days, `GRIDOWL_FIELD_RAW_DAYS`), `different` (another value is
  stored for that time; the first stays), `too_many_channels`. Never send those again.
- 401, 429 and 5xx: keep the batch and try later. 413 and 422: the batch itself is wrong; it is
  put aside, not repeated.
- Values sent under a wrong clock are kept but marked; a later value of the same time replaces them.
- Simulator: `sim/field/site.py`; against a running gridowl `python -m sim.field --key gwf_...`.

## Devices

| | InHand IG502 | Teltonika RUT956, TRB246 |
| --- | --- | --- |
| Ports | 2 serial: RS-232 + RS-485, or 2 × RS-485 | RS-232 and RS-485, Ethernet |
| Modbus RTU/TCP | yes (Device Supervisor) | yes |
| DLMS/COSEM | not listed; DLT645, IEC 101/104 are | client package on RUT956, read only; TRB246 not confirmed |
| IEC 62056-21 mode C | not listed: own Python program | "not supported"; Lua or other way to be tried |
| Sending | MQTT with own script for the message | HTTP and MQTT, TLS with certificate, own format or Lua |
| When the line is down | kept in its database, sent in order later | DLMS values in volatile memory; other values RAM or flash, size not given |
| Own programs | Python; Docker only on larger models | Lua, packages |

The owner has an IG502 with the EMEA/APAC modem (LTE Cat 4) and firmware from 2023.
Sources: inhand.com product page and IG502 manual, Device Supervisor manual (readthedocs),
wiki.teltonika-networks.com (`RUT956_Data_to_Server`, `RUT956_DLMS`, `RUT956_Modbus`).

**Choice:** IG502 first, since it is there and keeps values through an outage. With an analyser
that speaks Modbus it needs settings only. Teltonika where the meter speaks DLMS, or where a
router is needed anyway. gridowl knows only its own message, so any other maker can be added by
a profile.

## Which meter

- **Own energy analyser with Modbus** (own current transformers): simplest, no permission of the
  grid company for the settlement meter; class of the analyser and transformers sets the error.
- **The settlement meter's own RS-485 port:** the technical specification of TEDAŞ asks for optical
  and RS-485 ports with IEC 62056-21 mode C and a load profile. The port may be in use by OSOS and
  the terminals are sealed: **only with the written consent of the grid company** (distribution
  company or TEİAŞ). The rule on this was not found; ask before touching it.
- **Inverter or plant controller by Modbus TCP:** for solar plants; no additional meter.

## Before a gateway goes into use

- Change the password on its label; the one it comes with is the same on every device.
- Newest firmware; web interface not reachable from the internet; private APN or outgoing only.
- Serial number, IMEI, SIM number and pictures of labels are private data: not in this repo.

## Compared with others

V-Sensor of VTC Enerji is that company's monitoring product beside V-Gen: cloud, OPC UA, Modbus,
MQTT and HTTP, reactive-energy watch, alarms (vtcenerji.com). gridowl does not become a general
monitoring system: only values that serve offer, schedule, settlement or plant supervision.

## Open

- Does the IG502's script reach an HTTPS address with its own certificate check? (step 4)
- Does the RUT956 read the load profile of a Turkish meter by DLMS? (step 5)
- Make and protocol of the owner's meters and analysers.
