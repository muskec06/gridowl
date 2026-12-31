# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from datetime import date, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.core.models import AuditLog, Organization, Role, User
from gridowl.core.time import day_hours, day_start
from gridowl.forecast.models import ForecastRun, ForecastValue, Method
from gridowl.market.models import MarketParameter, ParameterKind
from gridowl.metering import readings
from gridowl.metering.models import Meter, Quality, SettlementUnit
from gridowl.offers import api, service
from gridowl.offers.lots import to_lots, to_mwh
from gridowl.settings import Settings
from sim.demo.seed import seed_master_data

TODAY, DAY = date(2026, 3, 10), date(2026, 3, 11)
NOW = day_start(TODAY) + timedelta(hours=11)


@pytest.mark.parametrize(
    ("mwh", "lots"),
    [(0, 0), (0.049, 0), (0.05, 1), (0.35, 4), (1.15, 12), (2.249999, 22), (7.1, 71)],
)
def test_lots(mwh: float, lots: int) -> None:
    assert to_lots(mwh) == lots
    assert to_lots(to_mwh(lots)) == lots


@pytest.fixture
def user(sign_in: SignIn) -> User:
    return sign_in(Role.OPERATOR)


@pytest.fixture
def unit(
    session: Session, user: User, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> SettlementUnit:
    def now() -> datetime:
        return NOW

    monkeypatch.setattr(api, "utc_now", now)
    monkeypatch.setattr(service, "utc_now", now)
    seed_master_data(session, user, settings)
    return session.scalars(
        select(SettlementUnit).where(SettlementUnit.name == "Demo Portfolio")
    ).one()


def _forecast(
    session: Session, unit: SettlementUnit, mwh: float, method: Method = Method.MODEL
) -> ForecastRun:
    run = ForecastRun(
        organization_id=unit.organization_id,
        settlement_unit_id=unit.id,
        day=DAY,
        issued_at=NOW - timedelta(minutes=30) + timedelta(seconds=mwh),
        method=method,
        input_hash="0" * 64,
        known_until=NOW,
        filled_share=0,
        correction=1,
        values=[ForecastValue(hour=h, mwh=mwh, uncorrected_mwh=mwh) for h in day_hours(DAY)],
    )
    session.add(run)
    session.commit()
    return run


def _owner(session: Session, unit: SettlementUnit) -> Organization:
    return session.get_one(Organization, unit.organization_id)


def _codes(offer: dict[str, Any]) -> dict[str, str]:
    return {issue["code"]: issue["level"] for issue in offer["issues"]}


def _change(offer: dict[str, Any], **change: Any) -> dict[str, Any]:
    lots = [hour["lots"] for hour in offer["hours"]]
    return {"lots": lots, "note": offer["note"]} | change


def test_from_forecast_to_approval(
    client: TestClient, session: Session, unit: SettlementUnit
) -> None:
    body = {"settlement_unit_id": unit.id, "day": str(DAY), "source": "forecast"}
    assert client.post("/api/offers", json=body).json()["code"] == "no_forecast"
    _forecast(session, unit, 2.03)
    first = client.post("/api/offers", json=body).json()
    assert (first["version"], first["state"], first["total_lots"]) == (1, "draft", 480)
    assert first["created_by"] == "Demo operator"
    assert first["rounding_mwh"] == pytest.approx(-0.72)
    assert (first["min_price"], first["max_price"], first["issues"]) == (0, 3400, [])
    url = f"/api/offers/{first['id']}"
    lots = [20] * 24
    lots[4] = 30
    good = client.put(url, json=_change(first, lots=lots)).json()
    assert good["issues"] == [{"code": "far_from_forecast", "level": "warning", "periods": [5]}]
    owner = _owner(session, unit)
    owner.separate_approval = True
    session.commit()
    assert client.post(f"{url}/approve").json()["code"] == "own_work"
    owner.separate_approval = False
    session.commit()
    done = client.post(f"{url}/approve").json()  # a warning does not block
    assert (done["state"], done["issues"]) == ("approved", [])
    assert done["approved_at"].startswith(NOW.isoformat()[:16])
    assert client.put(url, json=_change(done)).json()["code"] == "not_a_draft"
    assert client.post(f"{url}/approve").json()["code"] == "not_a_draft"

    # a second version replaces the first only when it is approved
    copy = client.post("/api/offers", json=body | {"source": "copy", "copy_of": first["id"]}).json()
    assert [hour["lots"] for hour in copy["hours"]] == lots
    assert service.approved(session, unit, DAY) is session.get(service.Offer, first["id"])
    assert (copy["min_price"], copy["max_price"]) == (0, 3400)
    # the rest of the rounding is not the person's change
    assert copy["rounding_mwh"] == pytest.approx(-0.72)
    client.post(f"/api/offers/{copy['id']}/approve")
    versions = client.get("/api/offers", params=body).json()
    assert [(v["version"], v["state"]) for v in versions] == [(2, "approved"), (1, "cancelled")]
    log = select(AuditLog.action).where(AuditLog.object_type == "offer").order_by(AuditLog.id)
    assert session.scalars(log).all() == [
        "create", "update", "approve", "create", "cancel", "approve"
    ]  # fmt: skip


def test_limits_that_change_after_the_offer_was_made(
    client: TestClient, session: Session, unit: SettlementUnit
) -> None:
    body = {"settlement_unit_id": unit.id, "day": str(DAY), "source": "manual", "lots": [20] * 24}
    made = client.post("/api/offers", json=body).json()
    url = f"/api/offers/{made['id']}"

    def limit(value: float) -> None:
        session.query(MarketParameter).delete()
        kind = ParameterKind.DAY_AHEAD_MAX
        session.add(MarketParameter(kind=kind, valid_from=DAY, value=value, source="test"))
        session.commit()

    limit(5000)  # only from the delivery day on, which is what counts
    [draft] = client.get("/api/offers", params=body).json()
    assert (draft["prices_current"], _codes(draft)) == (False, {"prices_limits": "error"})
    assert client.post(f"{url}/approve").json()["code"] == "offer_prices_limits"
    saved = client.put(url, json=_change(draft)).json()
    assert (saved["max_price"], saved["prices_current"], saved["issues"]) == (5000, True, [])
    assert client.post(f"{url}/approve").json()["state"] == "approved"
    assert client.post(f"{url}/files/hourly_offer").status_code == 200
    limit(6000)
    assert client.post(f"{url}/files/hourly_offer").json()["code"] == "offer_prices_limits"
    again = body | {"source": "copy", "copy_of": made["id"]}
    del again["lots"]
    assert client.post("/api/offers", json=again).json()["max_price"] == 6000


def test_nearest_day_with_an_offer(client: TestClient, unit: SettlementUnit) -> None:
    def nearest(day: date) -> str | None:
        at = {"settlement_unit_id": unit.id, "day": str(day)}
        return client.get("/api/offers/nearest", params=at).json()["day"]

    assert nearest(TODAY) is None
    for days in (1, 5):
        body = {"settlement_unit_id": unit.id, "day": str(TODAY + timedelta(days=days))}
        client.post("/api/offers", json=body | {"source": "manual", "lots": [0] * 24})
    first, last = str(DAY), str(TODAY + timedelta(days=5))
    asked = {0: first, 2: first, 3: first, 4: last, 9: last}
    assert {n: nearest(TODAY + timedelta(days=n)) for n in asked} == asked


def test_first_settings_made_by_two_requests_at_once(
    engine: Engine, session: Session, user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    organization_id, look = user.organization_id, session.scalar
    session.commit()

    def late(query: Any) -> Any:
        found = look(query)
        with Session(engine) as other:  # the other request, right after this one has looked
            service.settings_of(other, organization_id)
            other.commit()
        return found

    monkeypatch.setattr(session, "scalar", late)
    session.rollback()
    row = service.settings_of(session, organization_id)
    assert row.id is not None
    session.commit()
    assert len(session.scalars(select(service.OfferSettings)).all()) == 1


def test_a_new_draft_cancels_the_open_one(
    client: TestClient, session: Session, unit: SettlementUnit
) -> None:
    limits = {
        "warn_forecast_percent": 10,
        "warn_week_percent": 20,
    }
    assert client.put("/api/offer-settings", json=limits).json() == limits
    assert client.get("/api/offer-settings").json() == limits
    _forecast(session, unit, 2.0, Method.WEEK_MEAN)
    body = {"settlement_unit_id": unit.id, "day": str(DAY), "source": "forecast"}
    assert _codes(client.post("/api/offers", json=body).json()) == {"forecast_simple": "warning"}
    _forecast(session, unit, 4.0)
    [offer] = client.get("/api/offers", params=body).json()
    assert _codes(offer) == {"forecast_newer": "warning", "far_from_forecast": "warning"}
    assert offer["rounding_mwh"] is None
    by_hand = body | {"source": "manual", "lots": [0] * 24}
    assert "empty" in _codes(client.post("/api/offers", json=by_hand).json())
    states = [offer["state"] for offer in client.get("/api/offers", params=body).json()]
    assert states == ["draft", "cancelled"]


def test_last_week_is_compared(client: TestClient, session: Session, unit: SettlementUnit) -> None:
    meters = session.scalars(select(Meter).where(Meter.settlement_unit_id == unit.id)).all()
    for meter in meters:
        values = [
            readings.HourValue(hour, 0.4, 0.0, Quality.MEASURED)
            for hour in day_hours(DAY - timedelta(days=7))
        ]
        readings.store(session, meter, values, "excel")
    session.commit()
    body = {"settlement_unit_id": unit.id, "day": str(DAY), "source": "manual"}
    offer = client.post("/api/offers", json=body | {"lots": [20] * 23 + [27]}).json()
    assert {hour["last_week_mwh"] for hour in offer["hours"]} == {2.0}
    assert offer["issues"][-1] == {
        "code": "far_from_last_week",
        "level": "warning",
        "periods": [24],
    }


def test_refusals(client: TestClient, unit: SettlementUnit, sign_in: SignIn) -> None:
    body = {"settlement_unit_id": unit.id, "day": str(DAY), "source": "manual"}

    def refused(**change: Any) -> tuple[int, str]:
        answer = client.post("/api/offers", json=body | change)
        return answer.status_code, answer.json().get("code", "")

    lots = [1] * 24
    assert refused(lots=[1] * 23) == (409, "hours_incomplete")
    assert refused(lots=lots, day=str(TODAY)) == (409, "day_passed")
    assert refused(lots=lots, settlement_unit_id=999) == (404, "not_found")
    assert refused(source="copy", copy_of=999) == (409, "no_offer")
    assert refused(source="copy")[0] == 422
    for wrong in ([-1] * 24, [1.5] * 24, None):
        assert refused(lots=wrong)[0] == 422
    offer = client.post("/api/offers", json=body | {"lots": lots}).json()
    url = f"/api/offers/{offer['id']}"

    sign_in(Role.VIEWER)
    assert client.get("/api/offers", params=body).status_code == 200
    assert client.post("/api/offers", json=body | {"lots": lots}).status_code == 403
    assert client.put(url, json=_change(offer)).status_code == 403
    assert client.post(f"{url}/approve").status_code == 403
    assert client.put("/api/offer-settings", json={}).status_code == 403
