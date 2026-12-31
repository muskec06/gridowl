# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Saying what a channel is."""

from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.core.models import Role
from gridowl.field.models import Channel, Gateway
from gridowl.metering.models import Direction, Meter, ReadingSource, Site


def test_a_channel_belongs_to_one_place(
    client: TestClient, session: Session, sign_in: SignIn
) -> None:
    own: dict[str, Any] = {"organization_id": sign_in(Role.OPERATOR).organization_id}
    site = Site(name="A", latitude=39, longitude=32, **own)
    meter = Meter(
        name="M", external_id="M", kind=Direction.CONSUMPTION, source=ReadingSource.EXCEL, **own
    )
    session.add_all([site, meter])
    session.flush()
    channels = [Channel(tag=tag, multiplier=1.0, **own) for tag in ("a", "b")]
    session.add(Gateway(name="Box", site_id=site.id, channels=channels, **own))
    session.commit()
    first, second = (row.id for row in channels)

    def name(row: int, **data: Any) -> tuple[int, Any]:
        answer = client.put(f"/api/gateway-channels/{row}", json=data)
        return answer.status_code, answer.json()

    assert name(first, quantity="energy_in")[1]["code"] == "one_place"
    status, row = name(first, quantity="energy_in", meter_id=meter.id, multiplier=40)
    assert (status, row["meter_id"], row["multiplier"]) == (200, meter.id, 40)
    assert name(second, quantity="energy_in", meter_id=meter.id)[1]["code"] == "channel_taken"
    assert name(second, quantity="power", meter_id=meter.id)[0] == 200
    assert name(second, quantity="power", meter_id=meter.id, multiplier=0)[0] == 422
    # taken back, the place is free for another channel
    assert name(first, quantity=None, meter_id=meter.id)[1]["meter_id"] is None
    assert name(second, quantity="energy_in", meter_id=meter.id)[0] == 200
