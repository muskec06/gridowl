# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Master data endpoints: everyone in the organization reads, operators write."""

from fastapi import APIRouter, status

from gridowl.core import records
from gridowl.core.auth import CurrentUser, OperatorUser
from gridowl.core.db import SessionDep
from gridowl.metering import schemas, service
from gridowl.metering.models import (
    Meter,
    Party,
    Plant,
    PortfolioMembership,
    SettlementUnit,
    Site,
)

router = APIRouter(tags=["master data"])
CREATED = status.HTTP_201_CREATED


@router.get("/parties")
def parties(user: CurrentUser, session: SessionDep) -> list[schemas.PartyOut]:
    return [schemas.PartyOut.model_validate(r) for r in records.list_own(session, Party, user)]


@router.post("/parties", status_code=CREATED)
def create_party(
    data: schemas.PartyIn, user: OperatorUser, session: SessionDep
) -> schemas.PartyOut:
    return schemas.PartyOut.model_validate(records.create(session, Party, data, user))


@router.put("/parties/{row_id}")
def update_party(
    row_id: int, data: schemas.PartyIn, user: OperatorUser, session: SessionDep
) -> schemas.PartyOut:
    return schemas.PartyOut.model_validate(records.update(session, Party, row_id, data, user))


@router.get("/sites")
def sites(user: CurrentUser, session: SessionDep) -> list[schemas.SiteOut]:
    return [schemas.SiteOut.model_validate(r) for r in records.list_own(session, Site, user)]


@router.post("/sites", status_code=CREATED)
def create_site(data: schemas.SiteIn, user: OperatorUser, session: SessionDep) -> schemas.SiteOut:
    return schemas.SiteOut.model_validate(records.create(session, Site, data, user))


@router.put("/sites/{row_id}")
def update_site(
    row_id: int, data: schemas.SiteIn, user: OperatorUser, session: SessionDep
) -> schemas.SiteOut:
    return schemas.SiteOut.model_validate(records.update(session, Site, row_id, data, user))


@router.get("/settlement-units")
def settlement_units(user: CurrentUser, session: SessionDep) -> list[schemas.SettlementUnitOut]:
    rows = records.list_own(session, SettlementUnit, user)
    return [schemas.SettlementUnitOut.model_validate(r) for r in rows]


@router.post("/settlement-units", status_code=CREATED)
def create_settlement_unit(
    data: schemas.SettlementUnitIn, user: OperatorUser, session: SessionDep
) -> schemas.SettlementUnitOut:
    row = records.create(session, SettlementUnit, data, user)
    return schemas.SettlementUnitOut.model_validate(row)


@router.put("/settlement-units/{row_id}")
def update_settlement_unit(
    row_id: int, data: schemas.SettlementUnitIn, user: OperatorUser, session: SessionDep
) -> schemas.SettlementUnitOut:
    row = records.update(session, SettlementUnit, row_id, data, user)
    return schemas.SettlementUnitOut.model_validate(row)


@router.get("/memberships")
def memberships(user: CurrentUser, session: SessionDep) -> list[schemas.MembershipOut]:
    rows = records.list_own(session, PortfolioMembership, user)
    return [schemas.MembershipOut.model_validate(r) for r in rows]


@router.post("/memberships", status_code=CREATED)
def create_membership(
    data: schemas.MembershipIn, user: OperatorUser, session: SessionDep
) -> schemas.MembershipOut:
    return schemas.MembershipOut.model_validate(service.save_membership(session, data, user))


@router.put("/memberships/{row_id}")
def update_membership(
    row_id: int, data: schemas.MembershipIn, user: OperatorUser, session: SessionDep
) -> schemas.MembershipOut:
    row = service.save_membership(session, data, user, row_id)
    return schemas.MembershipOut.model_validate(row)


@router.get("/meters")
def meters(user: CurrentUser, session: SessionDep) -> list[schemas.MeterOut]:
    return [schemas.MeterOut.model_validate(r) for r in records.list_own(session, Meter, user)]


@router.get("/meters/{row_id}")
def meter(row_id: int, user: CurrentUser, session: SessionDep) -> schemas.MeterOut:
    return schemas.MeterOut.model_validate(records.get_own(session, Meter, row_id, user))


@router.post("/meters", status_code=CREATED)
def create_meter(
    data: schemas.MeterIn, user: OperatorUser, session: SessionDep
) -> schemas.MeterOut:
    return schemas.MeterOut.model_validate(service.save_meter(session, data, user))


@router.put("/meters/{row_id}")
def update_meter(
    row_id: int, data: schemas.MeterIn, user: OperatorUser, session: SessionDep
) -> schemas.MeterOut:
    return schemas.MeterOut.model_validate(service.save_meter(session, data, user, row_id))


@router.get("/plants")
def plants(user: CurrentUser, session: SessionDep) -> list[schemas.PlantOut]:
    return [schemas.PlantOut.model_validate(r) for r in records.list_own(session, Plant, user)]


@router.post("/plants", status_code=CREATED)
def create_plant(
    data: schemas.PlantIn, user: OperatorUser, session: SessionDep
) -> schemas.PlantOut:
    return schemas.PlantOut.model_validate(service.save_plant(session, data, user))


@router.put("/plants/{row_id}")
def update_plant(
    row_id: int, data: schemas.PlantIn, user: OperatorUser, session: SessionDep
) -> schemas.PlantOut:
    return schemas.PlantOut.model_validate(service.save_plant(session, data, user, row_id))
