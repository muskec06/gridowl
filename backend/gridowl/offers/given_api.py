# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Endpoints for the offers that were really given without gridowl."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Response, UploadFile, status
from pydantic import BaseModel, Field

from gridowl.core import records
from gridowl.core.auth import CurrentUser, OperatorUser
from gridowl.core.db import SessionDep
from gridowl.core.errors import Problem
from gridowl.core.export import XLSX
from gridowl.metering.models import SettlementUnit
from gridowl.offers import given

router = APIRouter(prefix="/given-offers", tags=["given offers"])
MAX_FILE_BYTES = 5_000_000

Lots = Annotated[int, Field(ge=0, le=given.MAX_LOTS)]


class GivenIn(BaseModel):
    settlement_unit_id: int
    day: date
    lots: list[Lots] | None  # None takes the day back


class GivenOut(BaseModel):
    lots: list[int] | None


class FileOut(BaseModel):
    days: int
    changed: int


@router.put("", status_code=status.HTTP_204_NO_CONTENT)
def put(data: GivenIn, user: OperatorUser, session: SessionDep) -> None:
    unit = records.get_own(session, SettlementUnit, data.settlement_unit_id, user)
    given.put(session, unit, data.day, data.lots, user)


@router.get("")
def of_day(settlement_unit_id: int, day: date, user: CurrentUser, session: SessionDep) -> GivenOut:
    unit = records.get_own(session, SettlementUnit, settlement_unit_id, user)
    return GivenOut(lots=given.given_lots(session, unit, day, day).get(day))


@router.get("/file")
def file(settlement_unit_id: int, period: date, user: CurrentUser, session: SessionDep) -> Response:
    """A month to fill in, with what is known."""
    unit = records.get_own(session, SettlementUnit, settlement_unit_id, user)
    name, content = given.write_file(session, unit, period.replace(day=1), user.locale)
    headers = {"Content-Disposition": f'attachment; filename="{name}"'}
    return Response(content, media_type=XLSX, headers=headers)


@router.post("/file")
def read_file(
    settlement_unit_id: int, file: UploadFile, user: OperatorUser, session: SessionDep
) -> FileOut:
    unit = records.get_own(session, SettlementUnit, settlement_unit_id, user)
    content = file.file.read(MAX_FILE_BYTES + 1)
    if len(content) > MAX_FILE_BYTES:
        raise Problem("file_too_large", "the file is too large", status=422, field="file")
    result = given.read_file(session, unit, content, user)
    return FileOut(days=result.days, changed=result.changed)
