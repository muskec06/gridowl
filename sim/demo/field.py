# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""A gateway in the demo: two analysers at one site, the last two days every quarter of an hour."""

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from gridowl.core import records
from gridowl.core.models import User
from gridowl.field import intake, service
from gridowl.field.models import Gateway as Device
from gridowl.field.models import Quantity
from gridowl.metering.models import Meter, Site
from sim.demo import consumption
from sim.field.site import Analyser, Gateway

QUARTER = timedelta(minutes=15)
KEEP = timedelta(days=90)
MEANT = {
    "kwh": Quantity.ENERGY_IN,
    "kvarh_ind": Quantity.REACTIVE_INDUCTIVE,
    "kvarh_cap": Quantity.REACTIVE_CAPACITIVE,
    "kw": Quantity.POWER,
    "volt": Quantity.VOLTAGE,
}  # the power factor is left for the reader to name


def deliver(session: Session, admin: User, now: datetime) -> None:
    sites = records.list_own(session, Site, admin)
    if not sites or records.list_own(session, Device, admin):
        return
    device, _ = service.add(
        session, service.GatewayIn(name="Demo Gateway", site_id=sites[0].id), admin
    )
    latest = now.replace(minute=now.minute // 15 * 15, second=0, microsecond=0)
    demo = consumption.METERS[:2]

    def post(batch: dict[str, Any]) -> int:
        intake.take(session, device, intake.Batch.model_validate(batch), now, KEEP)
        session.commit()
        return 200

    began = latest - timedelta(days=60)
    names = {f"m{n}": Analyser(m.meter_id, began) for n, m in enumerate(demo, 1)}
    gateway = Gateway(names, post)
    for n in range(2 * 96, -1, -1):
        gateway.read(latest - n * QUARTER)
    gateway.send(now)

    known = {meter.external_id: meter.id for meter in records.list_own(session, Meter, admin)}
    session.refresh(device)
    for channel in device.channels:
        name, tag = channel.tag.split(".")
        meter_id = known.get(names[name].meter_id)
        if tag in MEANT and meter_id:
            data = service.ChannelIn(quantity=MEANT[tag], meter_id=meter_id)
            service.name_channel(session, channel.id, data, admin)
