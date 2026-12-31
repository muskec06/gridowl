# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Who may call what, for every endpoint. A new endpoint fails here until it has its line."""

import re
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn
from gridowl.connectors.models import ConnectorAccount, ConnectorKind
from gridowl.core.models import Organization, OrganizationKind, Role
from gridowl.core.time import day_start, market_day_period, utc_now
from gridowl.field.models import Channel, Gateway
from gridowl.forecast.models import ForecastModel
from gridowl.generation.models import Outage, OutageReason, Plan, PlanHour, PlanSource
from gridowl.jobs.models import Job, JobRun, RunState
from gridowl.metering.models import (
    Direction,
    ImportLayout,
    LicenseType,
    Meter,
    Party,
    PortfolioMembership,
    ReadingSource,
    SettlementUnit,
    Site,
    Technology,
)
from gridowl.metering.models import Plant as PlantRow
from gridowl.offers.models import Offer, OfferHour, OfferSource
from gridowl.settlement.models import SettledMeter, Settlement

DAY = market_day_period(utc_now())[0] + timedelta(days=1)

ANYONE = "GET /health, POST /login, POST /logout, POST /welcome, POST /field/v1/readings"
SIGNED_IN = """
GET /me, POST /me/second-factor, POST /me/second-factor/confirm,
POST /me/second-factor/recovery-codes, POST /me/second-factor/off,
POST /me/password, POST /me/sign-out-everywhere, POST /export/xlsx,
GET /import-layouts, GET /parties, GET /sites, GET /settlement-units, GET /memberships,
GET /meters, GET /meters/status, GET /meters/{row_id}, GET /meters/{row_id}/readings,
GET /gateways, GET /gateways/comparison,
GET /plants, GET /plants/status, GET /plants/{row_id}/readings, GET /plants/{row_id}/availability,
GET /plants/{row_id}/income, GET /readings/total, GET /readings/rate, GET /connector-accounts,
GET /weather/status, GET /holidays, GET /forecast/models, GET /forecast/runs,
GET /forecast/days/{day}, GET /forecast/accuracy, GET /forecast/backtests,
GET /offer-settings, GET /offers, GET /offers/nearest, GET /today, GET /first-steps, GET /deadlines,
GET /market-offer,
GET /market-offer/result, GET /outages, GET /plans, GET /system-notice,
GET /system-notice/instructions, GET /settlement/months, GET /settlement/comparison,
GET /settlement/comparison/{meter_id}, GET /settlement/imbalance/participants,
GET /settlement/imbalance/month, GET /settlement/imbalance/day,
GET /settlement/deviation/month, GET /settlement/report,
GET /settlement/report/file,
GET /settlement/shadow, GET /settlement/shadow/file, GET /given-offers, GET /given-offers/file,
GET /settlement/payments, GET /market, GET /notifications,
POST /notifications/read, GET /notification-settings, PUT /notification-settings,
GET /jobs, GET /jobs/runs, GET /jobs/runs/{run_id}/log
"""
OPERATORS = """
POST /parties, PUT /parties/{row_id}, POST /sites, PUT /sites/{row_id},
POST /settlement-units, PUT /settlement-units/{row_id}, POST /memberships,
PUT /memberships/{row_id}, POST /meters, PUT /meters/{row_id}, POST /plants,
PUT /plants/{row_id}, POST /meters/{row_id}/sync, POST /imports/meter-excel,
POST /imports/inspect, POST /import-layouts, PUT /given-offers,
POST /given-offers/file, DELETE /import-layouts/{row_id}, PUT /gateway-channels/{row_id},
POST /connector-accounts/{row_id}/test, PUT /holidays/{day}, DELETE /holidays/{day},
POST /forecast/models/{model_id}/activate, POST /forecast/runs, PUT /offer-settings,
POST /offers, PUT /offers/{offer_id}, POST /offers/{offer_id}/approve,
POST /offers/{offer_id}/files/{kind}, PUT /deadlines, GET /market-offer/preview,
POST /market-offer/send, POST /market-offer/check, POST /outages, PUT /outages/{row_id},
POST /plans, PUT /plans/{row_id}, POST /plans/{row_id}/approve, POST /plans/{row_id}/file,
GET /system-notice/preview, POST /system-notice/send, POST /system-notice/check,
PUT /jobs/{row_id}, POST /jobs/{row_id}/run
"""
ADMINS = """
GET /organization-rules, PUT /organization-rules,
DELETE /users/{user_id}/second-factor,
GET /users, POST /users, PUT /users/{user_id}, POST /users/{user_id}/invitation,
POST /connector-accounts, PUT /connector-accounts/{row_id},
POST /gateways, PUT /gateways/{row_id}, POST /gateways/{row_id}/key,
DELETE /gateways/{row_id}/key, GET /audit, GET /audit/filters
"""
# admins of the first organization
HOSTS = """
GET /system, GET /backups, POST /backups, GET /market-parameters, POST /market-parameters,
DELETE /market-parameters/{parameter_id}
"""


def _routes(text: str) -> set[tuple[str, str]]:
    pairs = (entry.split() for entry in re.split(r",\s*", text.strip()))
    return {(method, f"/api{path}") for method, path in pairs}


LOWEST = {
    route: role
    for text, role in ((SIGNED_IN, Role.VIEWER), (OPERATORS, Role.OPERATOR), (ADMINS, Role.ADMIN))
    for route in _routes(text)
} | dict.fromkeys(_routes(HOSTS), Role.ADMIN)
RANK = [Role.VIEWER, Role.OPERATOR, Role.ADMIN]
ENDS_THE_SESSION = {("POST", "/api/me/sign-out-everywhere")}


def _operations(app: FastAPI) -> dict[tuple[str, str], dict[str, Any]]:
    return {
        (method.upper(), path): operation
        for path, methods in app.openapi()["paths"].items()
        for method, operation in methods.items()
    }


def test_every_endpoint_has_its_line(app: FastAPI) -> None:
    assert set(_operations(app)) == set(LOWEST) | _routes(ANYONE)


def test_nobody_gets_in_without_signing_in(client: TestClient) -> None:
    for method, path in LOWEST:
        assert client.request(method, re.sub(r"[{}]", "", path)).status_code == 401, (method, path)


@pytest.mark.parametrize("role", RANK)
def test_every_role_gets_what_is_its_own(client: TestClient, sign_in: SignIn, role: Role) -> None:
    """The role is looked at before anything else, so an empty request shows it."""
    sign_in(role)
    for route in LOWEST.keys() - ENDS_THE_SESSION:
        method, path = route
        status = client.request(method, path.replace("{day}", str(DAY))).status_code
        refused = RANK.index(role) < RANK.index(LOWEST[route])
        assert (status == 403) == refused, (role, route, status)


def test_an_admin_of_another_organization_is_no_host(
    client: TestClient, session: Session, organization: Organization, sign_in: SignIn
) -> None:
    other = Organization(name="Other", kind=OrganizationKind.SUPPLIER)
    session.add(other)
    session.commit()
    sign_in(Role.ADMIN, other.id)
    for method, path in _routes(HOSTS):
        assert client.request(method, path).status_code == 403, path


World = dict[str, int]


def _world(session: Session, name: str) -> tuple[Organization, World]:
    """An organization with one record of everything."""
    organization = Organization(name=name, kind=OrganizationKind.SUPPLIER)
    session.add(organization)
    session.flush()
    own = {"organization_id": organization.id}
    ids: World = {}

    def add(key: str, row: Any) -> int:
        session.add(row)
        session.flush()
        ids[key] = row.id
        return row.id

    party = add("party", Party(name=name, **own))
    site = add("site", Site(name=name, latitude=39.0, longitude=32.0, **own))
    unit = add(
        "unit",
        SettlementUnit(name=name, direction=Direction.GENERATION, party_id=party, **own),
    )
    add(
        "membership",
        PortfolioMembership(
            settlement_unit_id=unit, acting_party_id=party, valid_from=date(2026, 1, 1), **own
        ),
    )
    account = add(
        "account",
        ConnectorAccount(
            name=name,
            kind=ConnectorKind.ARIL,
            base_url="http://sim/aril-a",
            user_name=name,
            secret="",
            **own,
        ),
    )
    meter = add(
        "meter",
        Meter(
            name=name,
            external_id=name,
            code=f"{name} code",
            kind=Direction.GENERATION,
            source=ReadingSource.ARIL,
            site_id=site,
            settlement_unit_id=unit,
            connector_account_id=account,
            **own,
        ),
    )
    add("layout", ImportLayout(name=name, spec=LAYOUT, **own))
    gateway = add("gateway", Gateway(name=name, site_id=site, **own))
    add("channel", Channel(gateway_id=gateway, tag="a", multiplier=1.0, **own))
    plant = add(
        "plant",
        PlantRow(
            name=name,
            technology=Technology.SOLAR,
            license_type=LicenseType.LICENSED,
            installed_mw=1.0,
            meter_id=meter,
            settlement_unit_id=unit,
            schedule_notification=True,
            **own,
        ),
    )
    add(
        "outage",
        Outage(
            plant_id=plant, start_at=utc_now(), available_mw=0, reason=OutageReason.FAULT, **own
        ),
    )
    hours = [day_start(DAY) + timedelta(hours=n) for n in range(24)]
    add(
        "plan",
        Plan(
            plant_id=plant,
            day=DAY,
            version=1,
            source=PlanSource.MANUAL,
            hours=[PlanHour(hour=hour, tenths=0) for hour in hours],
            **own,
        ),
    )
    add(
        "offer",
        Offer(
            settlement_unit_id=unit,
            day=DAY,
            version=1,
            source=OfferSource.MANUAL,
            hours=[OfferHour(hour=hour, lots=0) for hour in hours],
            **own,
        ),
    )
    add(
        "model",
        ForecastModel(
            settlement_unit_id=unit,
            version=1,
            trained_at=utc_now(),
            first_day=DAY,
            last_day=DAY,
            features_version="1",
            data_hash="",
            metrics={},
            members=[],
            active=False,
            **own,
        ),
    )
    month = DAY.replace(day=1)
    settlement = add(
        "settlement",
        Settlement(
            party_id=party,
            period=month,
            version=month,
            published_at=utc_now(),
            received_at=utc_now(),
            **own,
        ),
    )
    session.add(SettledMeter(settlement_id=settlement, code=f"{name} code", read=True))
    job = add("job", Job(kind="payments", schedule="09:00", parameters={}, **own))
    add("run", JobRun(job_id=job, target_day=DAY, state=RunState.OK, log=name))
    session.commit()
    return organization, ids


LAYOUT = {
    "header_row": 1,
    "time": {"index": 0, "name": "T"},
    "consumption": {"index": 1, "name": "C"},
    "meter_from": "choice",
    "unit": "kWh",
    "minutes": 60,
    "clock": "start",
}
# which record an id in an address or a body means
NAMED = {
    "party_id": "party",
    "acting_party_id": "party",
    "site_id": "site",
    "settlement_unit_id": "unit",
    "connector_account_id": "account",
    "meter_id": "meter",
    "plant_id": "plant",
    "offer_id": "offer",
    "model_id": "model",
    "run_id": "run",
}
COLLECTION = {
    "parties": "party",
    "sites": "site",
    "settlement-units": "unit",
    "memberships": "membership",
    "meters": "meter",
    "plants": "plant",
    "connector-accounts": "account",
    "outages": "outage",
    "plans": "plan",
    "jobs": "job",
    "offers": "offer",
    "import-layouts": "layout",
    "gateways": "gateway",
    "gateway-channels": "channel",
}
OPTIONAL = {"site_id", "meter_id", "connector_account_id", "settlement_unit_id", "party_id"}
# what is said of a record that does not exist, when it is not the one in the address
NOT_THERE = {"unknown_reference", "no_offer", "no_plan"}
SENT_TOO = {"password", "valid_to", "copy_of"}
VALUES: dict[str, Any] = {
    "name": "New",
    "latitude": 39.0,
    "longitude": 32.0,
    "direction": "generation",
    "valid_from": "2025-01-01",
    "valid_to": "2025-02-01",
    "external_id": "new",
    "technology": "solar",
    "license_type": "licensed",
    "installed_mw": 1.0,
    "base_url": "http://sim/aril-a",
    "user_name": "u",
    "password": "p",
    "first": str(DAY),
    "last": str(DAY),
    "from": str(DAY),
    "to": str(DAY),
    "day": str(DAY),
    "period": str(DAY.replace(day=1)),
    "lots": [0] * 24,
    "mw": [0.0] * 24,
    "market_version": None,
    "total_lots": 0,
    "start_at": utc_now().isoformat(),
    "schedule": "09:00",
    "enabled": True,
    "offer_ids": [1],  # compared with the approved ones, never looked up
    "seen": "",
    "spec": LAYOUT,
    "total_mwh": 0,
    "quantity": "energy_in",
}


def _kind_of(path: str, name: str) -> str | None:
    if name == "row_id":
        return COLLECTION[path.split("/")[2]]
    if name == "copy_of":
        return COLLECTION[path.split("/")[2]]
    return NAMED.get(name)


def _value(path: str, name: str, schema: dict[str, Any], components: dict[str, Any]) -> Any:
    if name == "kind" and path == "/api/connector-accounts/{row_id}":
        return "aril"
    if name == "kind" and path.startswith("/api/meters"):
        return "generation"
    if name == "source" and path in ("/api/offers", "/api/plans"):
        return "copy"
    if name in VALUES:
        return VALUES[name]
    if "$ref" in schema:
        return components[schema["$ref"].split("/")[-1]]["enum"][0]
    return schema["enum"][0]


def _cases(app: FastAPI) -> list[tuple[str, str, str, str]]:
    """Every id that an endpoint takes: method, path, where it stands, its name."""
    components = app.openapi()["components"]["schemas"]
    found: list[tuple[str, str, str, str]] = []
    for (method, path), operation in _operations(app).items():
        for given in operation.get("parameters", []):
            if _kind_of(path, given["name"]):
                found.append((method, path, given["in"], given["name"]))
        for name in _body(operation, components):
            if _kind_of(path, name):
                found.append((method, path, "body", name))
    return found


def _body(operation: dict[str, Any], components: dict[str, Any]) -> dict[str, Any]:
    content = operation.get("requestBody", {}).get("content", {}).get("application/json")
    if content is None:
        return {}
    return components[content["schema"]["$ref"].split("/")[-1]]["properties"]


@pytest.mark.parametrize("foreign_one", [True, False], ids=["theirs", "own"])
def test_records_of_others_do_not_exist(
    app: FastAPI, client: TestClient, session: Session, sign_in: SignIn, foreign_one: bool
) -> None:
    """Every id in turn is one of another organization's, while the others are the own ones. The
    same requests with own ids only must find their records, or the first half proves nothing."""
    _, theirs = _world(session, "Secret")
    mine_organization, mine = _world(session, "Mine")
    sign_in(Role.ADMIN, mine_organization.id)
    operations = _operations(app)
    components = app.openapi()["components"]["schemas"]
    cases = _cases(app)
    assert len(cases) > 50

    for method, path, where, foreign in cases:
        operation = operations[method, path]

        def one(name: str, schema: dict[str, Any], place: str) -> Any:
            kind = _kind_of(path, name)  # noqa: B023
            if kind is None:
                return _value(path, name, schema, components)  # noqa: B023
            strange = foreign_one and (place, name) == (where, foreign)  # noqa: B023
            return (theirs if strange else mine)[kind]

        address = path
        query: dict[str, Any] = {}
        body: dict[str, Any] = {}
        for given in operation.get("parameters", []):
            name = given["name"]
            if not given["required"] and (given["in"], name) != (where, foreign):
                continue
            value = one(name, given["schema"], given["in"])
            if given["in"] == "path":
                address = address.replace(f"{{{name}}}", str(value))
            else:
                query[name] = value
        properties = _body(operation, components)
        required: set[str] = set()
        if properties:
            schema = operation["requestBody"]["content"]["application/json"]["schema"]
            required = set(components[schema["$ref"].split("/")[-1]].get("required", []))
        for name, schema in properties.items():
            if name in required or name == foreign or name in OPTIONAL or name in SENT_TOO:
                body[name] = one(name, schema, "body")
        forms = operation.get("requestBody", {}).get("content", {})
        files = {"file": ("a.xlsx", b"x")} if "multipart/form-data" in forms else None
        response = client.request(
            method, address, params=query, json=body if properties else None, files=files
        )
        about = (method, path, foreign, response.status_code, response.text[:200])
        assert "Secret" not in response.text, about
        assert response.status_code < 500, about
        refused = response.status_code >= 400
        code = response.json().get("code") if refused else None
        assert (response.status_code == 404 or code in NOT_THERE) == foreign_one, about


def test_lists_hold_only_the_own_records(
    app: FastAPI, client: TestClient, session: Session, sign_in: SignIn
) -> None:
    _world(session, "Secret")
    mine_organization, mine = _world(session, "Mine")
    sign_in(Role.ADMIN, mine_organization.id)
    checked = 0
    for method, path in _operations(app):
        if method != "GET" or "{" in path:
            continue
        query = {name: VALUES[name] for name in ("day", "from", "to", "period")}
        query |= {"year": DAY.year, "party_id": mine["party"], "settlement_unit_id": mine["unit"]}
        query |= {"plant_id": mine["plant"], "kind": "schedule"}
        response = client.get(path, params=query)
        assert "Secret" not in response.text, path
        checked += response.status_code == 200
    assert checked > 30


def test_the_world_is_complete(session: Session) -> None:
    _world(session, "Demo")
    assert session.scalars(select(Job)).one().kind == "payments"
