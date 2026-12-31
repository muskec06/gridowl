# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Master data endpoints: everyone in the organization reads, operators write."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Form, Query, Request, UploadFile, status
from pydantic import Json

from gridowl.connectors import meter_layout
from gridowl.connectors.meter_excel import FileProblem
from gridowl.connectors.meter_layout import Layout
from gridowl.core import records
from gridowl.core.auth import CurrentUser, OperatorUser
from gridowl.core.db import SessionDep
from gridowl.core.errors import Problem
from gridowl.core.time import utc_now
from gridowl.metering import gaps, imports, readings, schemas, service
from gridowl.metering import plants as plant_figures
from gridowl.metering.models import (
    Direction,
    ImportLayout,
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


@router.get("/meters/status")
def meter_status(user: CurrentUser, session: SessionDep) -> list[schemas.MeterStatusOut]:
    """Newest reading of every active meter, and which meters are late."""
    active = [m for m in records.list_own(session, Meter, user) if m.active]
    rows = gaps.status(session, active, utc_now())
    return [schemas.MeterStatusOut.model_validate(r) for r in rows]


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


@router.get("/plants/status")
def plant_status(user: CurrentUser, session: SessionDep) -> list[schemas.PlantStatusOut]:
    """Generation of every plant, today and lately."""
    now = utc_now()
    rows = [plant_figures.status(session, p, now) for p in records.list_own(session, Plant, user)]
    return [schemas.PlantStatusOut.model_validate(r) for r in rows]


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


FirstDay = Annotated[date, Query(alias="from")]
LastDay = Annotated[date, Query(alias="to")]
MAX_DAYS = {readings.Step.HOUR: 400, readings.Step.DAY: 4000, readings.Step.MONTH: 4000}


def _check_range(first: date, last: date, step: readings.Step) -> None:
    if last < first:
        raise Problem("invalid_period", "ends before it starts", status=422, field="to")
    if (last - first).days >= MAX_DAYS[step]:
        raise Problem("range_too_long", "the range is too long", status=422, field="to")


@router.get("/meters/{row_id}/readings")
def meter_readings(
    row_id: int,
    first: FirstDay,
    last: LastDay,
    user: CurrentUser,
    session: SessionDep,
    step: readings.Step = readings.Step.HOUR,
) -> list[schemas.BucketOut]:
    """One meter's hours, days or months; both market days are included."""
    _check_range(first, last, step)
    row = records.get_own(session, Meter, row_id, user)
    buckets = readings.total(session, [row.id], first, last, step)
    return [schemas.BucketOut.model_validate(b) for b in buckets]


@router.get("/plants/{row_id}/readings")
def plant_readings(
    row_id: int,
    first: FirstDay,
    last: LastDay,
    user: CurrentUser,
    session: SessionDep,
    step: readings.Step = readings.Step.HOUR,
) -> list[schemas.PlantBucketOut]:
    """A plant's hours, days or months; empty when it has no meter."""
    _check_range(first, last, step)
    row = records.get_own(session, Plant, row_id, user)
    return [
        schemas.PlantBucketOut.model_validate(
            schemas.BucketOut.model_validate(found.bucket).model_dump() | {"above": found.above}
        )
        for found in plant_figures.generation(session, row, first, last, step)
    ]


@router.post("/meters/{row_id}/sync")
def sync_meter(
    row_id: int,
    data: schemas.SyncIn,
    user: OperatorUser,
    session: SessionDep,
    request: Request,
) -> schemas.StoreOut:
    """Fetch readings from the meter's portal now."""
    _check_range(data.first, data.last, readings.Step.HOUR)
    row = records.get_own(session, Meter, row_id, user)
    result = service.sync_meter(
        session, row, data.first, data.last, request.app.state.settings, user
    )
    return schemas.StoreOut.model_validate(result)


@router.get("/readings/total")
def total_readings(
    first: FirstDay,
    last: LastDay,
    user: CurrentUser,
    session: SessionDep,
    kind: Direction = Direction.CONSUMPTION,
    step: readings.Step = readings.Step.HOUR,
) -> list[schemas.BucketOut]:
    """Sum of the organization's active meters of one kind."""
    _check_range(first, last, step)
    ids = [m.id for m in records.list_own(session, Meter, user) if m.active and m.kind is kind]
    buckets = readings.total(session, ids, first, last, step)
    return [schemas.BucketOut.model_validate(b) for b in buckets]


@router.get("/readings/rate")
def reading_rate(
    first: FirstDay, last: LastDay, user: CurrentUser, session: SessionDep
) -> list[schemas.MeterRateOut]:
    """Hours due and arrived per active meter and market day."""
    _check_range(first, last, readings.Step.HOUR)
    active = [m for m in records.list_own(session, Meter, user) if m.active]
    rows = gaps.reading_rate(session, active, first, last, utc_now())
    return [schemas.MeterRateOut.model_validate(r) for r in rows]


MAX_FILES = 100
MAX_FILE_BYTES = 5_000_000


def _content(file: UploadFile) -> bytes:
    content = file.file.read(MAX_FILE_BYTES + 1)
    if len(content) > MAX_FILE_BYTES:
        raise Problem("file_too_large", "a file is too large", status=422, field="files")
    return content


@router.post("/imports/inspect")
def inspect_workbook(
    file: UploadFile, user: OperatorUser, session: SessionDep
) -> schemas.WorkbookOut:
    """The first rows of a workbook and what they look like, for describing its layout."""
    try:
        book = meter_layout.open_book(_content(file))
    except FileProblem as problem:
        raise Problem(problem.code, "the file cannot be read", status=422) from None
    numbers = {m.external_id for m in records.list_own(session, Meter, user)}
    draft = meter_layout.guess(book, file.filename or "", numbers)
    return schemas.WorkbookOut(
        sheets=meter_layout.shown(book), draft=schemas.DraftOut.model_validate(draft)
    )


@router.get("/import-layouts")
def import_layouts(user: CurrentUser, session: SessionDep) -> list[schemas.LayoutOut]:
    rows = records.list_own(session, ImportLayout, user)
    return [schemas.LayoutOut.model_validate(row) for row in rows]


@router.post("/import-layouts", status_code=CREATED)
def create_import_layout(
    data: schemas.LayoutIn, user: OperatorUser, session: SessionDep
) -> schemas.LayoutOut:
    return schemas.LayoutOut.model_validate(records.create(session, ImportLayout, data, user))


@router.delete("/import-layouts/{row_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_import_layout(row_id: int, user: OperatorUser, session: SessionDep) -> None:
    records.delete(session, ImportLayout, row_id, user)


@router.post("/imports/meter-excel")
def import_meter_excel(
    files: list[UploadFile],
    user: OperatorUser,
    session: SessionDep,
    confirm: bool = False,
    layout: Annotated[Json[Layout] | None, Form()] = None,
    meters: Annotated[Json[dict[str, int]] | None, Form()] = None,
) -> schemas.ImportOut:
    """Preview of the files; the same files again with `confirm` are stored. A `layout` is one
    that is being described: it is tried, not stored. `meters`: file name to id of the meter."""
    if layout and confirm:
        raise Problem("layout_not_saved", "save the layout first")
    if len(files) > MAX_FILES:
        raise Problem("too_many_files", "too many files at once", status=422, field="files")
    contents = [(file.filename or "", _content(file)) for file in files]
    reports = imports.import_workbooks(
        session, contents, user, utc_now(), confirm=confirm, trial=layout, chosen=meters
    )
    return schemas.ImportOut(
        stored=confirm, files=[schemas.FileReportOut.model_validate(r) for r in reports]
    )
