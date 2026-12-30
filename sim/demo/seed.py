# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Enter the demo master data through the same rules a user goes through."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.connectors.base import ParticipantRole
from gridowl.connectors.models import ConnectorAccount, ConnectorKind
from gridowl.connectors.schemas import AccountIn
from gridowl.connectors.service import market_account, save_account
from gridowl.core import records
from gridowl.core.db import make_engine, make_session_factory
from gridowl.core.models import Role, User
from gridowl.metering import service
from gridowl.metering.models import (
    Direction,
    LicenseType,
    Meter,
    Party,
    ReadingSource,
    SettlementUnit,
    Site,
    Technology,
)
from gridowl.metering.schemas import (
    MembershipIn,
    MeterIn,
    PartyIn,
    PlantIn,
    SettlementUnitIn,
    SiteIn,
)
from gridowl.settings import Settings, get_settings
from sim.aril.app import PASSWORD, USER
from sim.demo.consumption import METERS
from sim.demo.generation import PLANTS
from sim.demo.weather import LATITUDE, LONGITUDE
from sim.epys.app import meter_code


def _portal(
    session: Session, user: User, settings: Settings, name: str, path: str
) -> ConnectorAccount:
    account = AccountIn(
        name=name,
        kind=ConnectorKind.ARIL,
        base_url=f"http://{settings.connector_hosts[0]}/{path}",
        user_name=USER,
        password=PASSWORD,
    )
    return save_account(session, account, user, settings)


def connect_epys(session: Session, user: User, settings: Settings) -> ConnectorAccount:
    """The supplier's connection to the simulated settlement system; made once."""
    supplier = next(p for p in records.list_own(session, Party, user) if p.name == "Demo Supply")
    account = market_account(session, supplier.id, ConnectorKind.EPYS)
    if account:
        return account
    data = AccountIn(
        name="Demo EPYS",
        kind=ConnectorKind.EPYS,
        base_url=f"http://{settings.connector_hosts[0]}/epys",
        user_name=USER,
        password=PASSWORD,
        party_id=supplier.id,
    )
    return save_account(session, data, user, settings)


def seed_master_data(session: Session, user: User, settings: Settings) -> bool:
    """Five consumption meters and two plants; False when the organization has meters already."""
    if records.list_own(session, Meter, user):
        return False
    supplier, owner, aggregator = (
        records.create(session, Party, PartyIn(name=name, code=code, role=role), user)
        for name, code, role in (
            ("Demo Supply", "DEMO-SUPPLY", ParticipantRole.RETAIL),
            ("Demo Generation", "DEMO-GENERATION", ParticipantRole.GENERATOR),
            ("Demo Aggregator", "DEMO-AGGREGATOR", ParticipantRole.WHOLESALE),
        )
    )
    place = SiteIn(name="Demo District", latitude=LATITUDE, longitude=LONGITUDE)
    site = records.create(session, Site, place, user)
    portfolio = records.create(
        session,
        SettlementUnit,
        SettlementUnitIn(
            name="Demo Portfolio",
            code="DEMO-UNIT-1",
            tpys_number=1,
            direction=Direction.CONSUMPTION,
            party_id=supplier.id,
        ),
        user,
    )
    for demo in METERS:
        service.save_meter(
            session,
            MeterIn(
                name=demo.name,
                external_id=demo.meter_id,
                serial=f"S{demo.meter_id}",
                code=meter_code(demo.meter_id),
                kind=Direction.CONSUMPTION,
                source=ReadingSource.EXCEL,
                site_id=site.id,
                settlement_unit_id=portfolio.id,
            ),
            user,
        )
    portals = {
        "hydro": _portal(session, user, settings, "Demo Portal A", "portal-a"),
        "solar": _portal(session, user, settings, "Demo Portal B", "portal-b"),
    }
    for plant in PLANTS:
        unit = records.create(
            session,
            SettlementUnit,
            SettlementUnitIn(
                name=plant.name,
                direction=Direction.GENERATION,
                party_id=owner.id,
                code=f"DEMO-{plant.kind.upper()}-1",
                tpys_number=2 if plant.kind == "hydro" else 3,
            ),
            user,
        )
        meter = service.save_meter(
            session,
            MeterIn(
                name=f"{plant.name} meter",
                external_id=plant.plant_id,
                serial=f"S{plant.plant_id}",
                code=meter_code(plant.plant_id),
                kind=Direction.GENERATION,
                source=ReadingSource.ARIL,
                site_id=site.id,
                settlement_unit_id=unit.id,
                connector_account_id=portals[plant.kind].id,
            ),
            user,
        )
        service.save_plant(
            session,
            PlantIn(
                name=plant.name,
                technology=Technology(plant.kind),
                license_type=LicenseType.LICENSED if plant.licensed else LicenseType.UNLICENSED,
                installed_mw=plant.capacity_kw / 1000,
                meter_id=meter.id,
                settlement_unit_id=unit.id,
            ),
            user,
        )
        if plant.licensed:
            service.save_membership(
                session,
                MembershipIn(
                    settlement_unit_id=unit.id,
                    acting_party_id=aggregator.id,
                    valid_from=date(2025, 1, 1),
                ),
                user,
            )
    return True


def main() -> None:
    with make_session_factory(make_engine(get_settings().database_url))() as session:
        admin = session.scalars(select(User).where(User.role == Role.ADMIN).limit(1)).one()
        done = seed_master_data(session, admin, get_settings())
    print("demo master data: " + ("created" if done else "skipped, meters exist"))


if __name__ == "__main__":
    main()
