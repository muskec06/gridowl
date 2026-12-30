# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Connector account endpoints: everyone sees the health, admins manage the accounts."""

from fastapi import APIRouter, Request, status

from gridowl.connectors import schemas, service
from gridowl.connectors.models import ConnectorAccount
from gridowl.core import records
from gridowl.core.auth import AdminUser, CurrentUser, OperatorUser
from gridowl.core.db import SessionDep

router = APIRouter(tags=["connections"])


@router.get("/connector-accounts")
def accounts(user: CurrentUser, session: SessionDep) -> list[schemas.AccountOut]:
    rows = records.list_own(session, ConnectorAccount, user)
    return [schemas.AccountOut.model_validate(r) for r in rows]


@router.post("/connector-accounts", status_code=status.HTTP_201_CREATED)
def create_account(
    data: schemas.AccountIn, user: AdminUser, session: SessionDep, request: Request
) -> schemas.AccountOut:
    row = service.save_account(session, data, user, request.app.state.settings)
    return schemas.AccountOut.model_validate(row)


@router.put("/connector-accounts/{row_id}")
def update_account(
    row_id: int, data: schemas.AccountIn, user: AdminUser, session: SessionDep, request: Request
) -> schemas.AccountOut:
    row = service.save_account(session, data, user, request.app.state.settings, row_id)
    return schemas.AccountOut.model_validate(row)


@router.post("/connector-accounts/{row_id}/test")
def test_account(
    row_id: int, user: OperatorUser, session: SessionDep, request: Request
) -> list[schemas.RemoteMeterOut]:
    """Sign in to the external system; a metering portal also lists the meters it shows."""
    account = records.get_own(session, ConnectorAccount, row_id, user)
    found = service.test_account(session, account, request.app.state.settings)
    return [schemas.RemoteMeterOut.model_validate(m) for m in found]
