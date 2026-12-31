# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""What a gateway sends, with every fault of the simulated site."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.core.models import AuditLog, Organization, Role
from gridowl.core.time import utc_now
from gridowl.field import intake
from gridowl.field.models import Channel, RawValue
from gridowl.field.service import forget_raw
from gridowl.metering.models import Site
from sim.field.site import Analyser, Gateway

QUARTER = timedelta(minutes=15)
METER = "90000001"


class Intake:
    """Sends as a gateway does and keeps the answers."""

    def __init__(self, client: TestClient, key: str) -> None:
        self.client, self.key = client, key
        self.answers: list[dict[str, Any]] = []

    def __call__(self, batch: Any) -> int:
        answer = self.client.post(
            "/api/field/v1/readings", json=batch, headers={"Authorization": f"Bearer {self.key}"}
        )
        self.answers.append(answer.json())
        return answer.status_code


@pytest.fixture
def post(client: TestClient, session: Session, sign_in: SignIn) -> Intake:
    user = sign_in(Role.ADMIN)
    site = Site(organization_id=user.organization_id, name="A", latitude=39, longitude=32)
    session.add(site)
    session.commit()
    made = client.post("/api/gateways", json={"name": "Box", "site_id": site.id})
    assert made.status_code == 201, made.text
    return Intake(client, made.json()["key"])


def _site(post: Intake, now: datetime, **options: Any) -> Gateway:
    return Gateway({"m1": Analyser(METER, now - timedelta(days=2))}, post, **options)


def _box(client: TestClient) -> dict[str, Any]:
    [box] = client.get("/api/gateways").json()
    return box


def _kwh(session: Session) -> list[tuple[datetime, float]]:
    query = (
        select(RawValue.at, RawValue.value)
        .join(Channel)
        .where(Channel.tag == "m1.kwh")
        .order_by(RawValue.at)
    )
    return [(at, value) for at, value in session.execute(query)]


def test_readings_arrive_and_make_their_channels(
    client: TestClient, session: Session, post: Intake
) -> None:
    now = utc_now().replace(microsecond=0)
    site = _site(post, now)
    for n in (2, 1, 0):
        site.read(now - n * QUARTER)
    assert site.send(now)
    assert post.answers[0]["stored"] == 18
    assert post.answers[0]["refused"] == {}
    box = _box(client)
    assert (box["has_key"], box["clock_wrong"], len(box["channels"])) == (True, False, 6)
    channel = next(row for row in box["channels"] if row["tag"] == "m1.kwh")
    assert channel["quantity"] is None  # nobody has said yet what it is
    rows = _kwh(session)
    assert [at for at, _ in rows] == [now - 2 * QUARTER, now - QUARTER, now]
    assert rows[0][1] < rows[1][1] < rows[2][1] == channel["last_value"]


def test_an_outage_leaves_no_gap(session: Session, post: Intake) -> None:
    now = utc_now().replace(microsecond=0)
    site = _site(post, now)
    site.line = False
    for n in range(300, 0, -1):
        site.read(now - n * timedelta(minutes=5))
        assert not site.send(now)
    site.line = True
    assert site.send(now)
    assert len(post.answers) == 2  # in batches
    assert len(_kwh(session)) == 300


@pytest.mark.parametrize("newest_first", [False, True])
def test_a_batch_sent_twice_and_out_of_order(
    client: TestClient, session: Session, post: Intake, newest_first: bool
) -> None:
    now = utc_now().replace(microsecond=0)
    site = _site(post, now, twice=True, newest_first=newest_first)
    for n in range(250, -1, -1):
        site.read(now - n * timedelta(minutes=1))
    assert site.send(now)
    assert sum(a["stored"] for a in post.answers) == 251 * 6
    assert sum(a["known"] for a in post.answers) == 251 * 6
    assert len(_kwh(session)) == 251
    assert datetime.fromisoformat(_box(client)["channels"][0]["last_at"]) == now


def test_a_wrong_clock_is_shown_and_its_times_give_way(
    client: TestClient, session: Session, post: Intake
) -> None:
    now = utc_now().replace(microsecond=0)
    site = _site(post, now, clock_off=timedelta(minutes=-30))
    site.read(now)
    site.send(now)
    box = _box(client)
    assert box["clock_wrong"] is True
    assert box["clock_off_seconds"] == pytest.approx(-1800, abs=30)
    assert set(session.scalars(select(RawValue.timed))) == {False}
    # put right, it reads the same moment again
    site.clock_off = timedelta()
    site.read(now - 2 * QUARTER)
    site.send(now)
    session.expire_all()
    assert set(session.scalars(select(RawValue.timed))) == {True}
    assert _box(client)["clock_wrong"] is False
    # and a wrong clock never replaces a right one
    site.clock_off = timedelta(minutes=-30)
    site.read(now)
    site.send(now)
    assert post.answers[-1]["stored"] == 0
    assert post.answers[-1]["refused"]["different"] >= 1


def test_a_clock_ahead_and_values_too_old_or_missing(session: Session, post: Intake) -> None:
    now = utc_now().replace(microsecond=0)
    ahead = _site(post, now, clock_off=timedelta(hours=1))
    ahead.read(now)
    ahead.send(now)
    assert post.answers[-1]["refused"] == {"future": 6}
    site = _site(post, now)
    site.read(now, broken=("m1",))
    site.send(now)
    assert post.answers[-1]["refused"] == {"no_value": 6}
    old = {"at": (now - timedelta(days=91)).isoformat(), "values": {"m1.kwh": 1}}
    post({"sent_at": now.isoformat(), "readings": [old]})
    assert post.answers[-1]["refused"] == {"too_old": 1}
    assert _kwh(session) == []


def test_a_reset_and_a_new_meter_are_stored_as_sent(session: Session, post: Intake) -> None:
    """What they mean for the energy is found later, from the raw counters."""
    now = utc_now().replace(microsecond=0)
    site = _site(post, now)
    site.analysers["m1"].resets = [now - 3 * QUARTER]
    site.analysers["m1"].replaced = {now - QUARTER: 5.0}
    for n in range(4, -1, -1):
        site.read(now - n * QUARTER)
    site.send(now)
    before, reset, grown, new, last = (value for _, value in _kwh(session))
    assert before > 48_000
    assert (reset, new) == (0, 5)
    assert grown > 0
    assert last > 5


def test_keys(client: TestClient, session: Session, post: Intake) -> None:
    now = utc_now().replace(microsecond=0)
    batch: dict[str, Any] = {"sent_at": now.isoformat(), "readings": []}
    old, box = post.key, _box(client)["id"]
    assert old not in str(client.get("/api/gateways").json())
    assert post(batch) == 200
    post.key = client.post(f"/api/gateways/{box}/key").json()["key"]
    assert post(batch) == 200
    assert Intake(client, old)(batch) == 401
    assert client.delete(f"/api/gateways/{box}/key").status_code == 204
    assert post(batch) == 401
    assert client.post("/api/field/v1/readings", json=batch).status_code == 401  # a user is none
    actions = list(session.scalars(select(AuditLog.action).order_by(AuditLog.id)))
    assert actions[1:] == ["create", "new_key", "new_key", "withdraw_key"]
    logged = str(list(session.execute(select(AuditLog.before, AuditLog.after))))
    assert "key_hash" not in logged


def test_a_closed_organization_delivers_nothing(session: Session, post: Intake) -> None:
    organization = session.scalars(select(Organization)).one()
    organization.active = False
    session.commit()
    assert post({"sent_at": utc_now().isoformat(), "readings": []}) == 401


def _batch(values: dict[str, Any], readings: int = 1) -> dict[str, Any]:
    now = utc_now()
    rows = [
        {"at": (now - timedelta(seconds=n)).isoformat(), "values": values} for n in range(readings)
    ]
    return {"sent_at": now.isoformat(), "readings": rows}


def test_limits(
    app: FastAPI, session: Session, post: Intake, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert post({"sent_at": "2026-03-10T10:00:00", "readings": []}) == 422  # no time zone
    assert post(_batch({"a": "x"})) == 422
    assert post(_batch({"<b>": 1})) == 422
    assert post(_batch({"a": 1}, intake.MAX_READINGS + 1)) == 422
    assert post.answers[-1]["code"] == "bad_batch"
    monkeypatch.setattr(intake, "MAX_VALUES", 5)
    assert post(_batch({"a": 1}, 6)) == 413
    monkeypatch.setattr(intake, "MAX_BYTES", 50)
    assert post(_batch({"a": 1})) == 413
    monkeypatch.undo()
    many = {f"c{n}": 1 for n in range(intake.MAX_CHANNELS + 3)}
    assert post(_batch(many)) == 200
    assert post.answers[-1]["refused"] == {"too_many_channels": 3}
    app.state.field_throttle = intake.Throttle(limit=2)
    assert [post(_batch({})) for _ in range(3)] == [200, 200, 429]
    assert session.scalar(select(func.count()).select_from(RawValue)) == intake.MAX_CHANNELS


def test_old_raw_values_go(session: Session, post: Intake) -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    site = _site(post, now)
    for n in range(4):
        site.read(now - n * timedelta(hours=1))
    site.send(now)
    organization = session.scalars(select(Organization)).one().id
    assert forget_raw(session, organization + 1, now) == 0
    assert forget_raw(session, organization, now - timedelta(minutes=90)) == 12
    assert len(_kwh(session)) == 2
