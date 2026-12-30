# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Create the first organization and its admin from the environment.

GRIDOWL_ADMIN_EMAIL, GRIDOWL_ADMIN_PASSWORD, GRIDOWL_ORGANIZATION (name) and
GRIDOWL_ORGANIZATION_KIND (supplier | generator | aggregator, default supplier).
Does nothing when a user already exists.
"""

import os
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl.core import audit
from gridowl.core.auth import hash_password
from gridowl.core.db import make_engine, make_session_factory
from gridowl.core.models import Organization, OrganizationKind, Role, User
from gridowl.settings import get_settings


def seed_admin(
    session: Session, organization: str, kind: OrganizationKind, email: str, password: str
) -> User | None:
    """Return the new admin, or None when the system already has a user."""
    if session.scalar(select(User.id).limit(1)) is not None:
        return None
    owner = Organization(name=organization, kind=kind)
    session.add(owner)
    session.flush()
    email = email.strip().lower()
    user = User(
        organization_id=owner.id,
        email=email,
        name=email.split("@")[0],
        password_hash=hash_password(password),
        role=Role.ADMIN,
    )
    session.add(user)
    session.flush()
    audit.record(session, "seed", "user", user.id, organization_id=owner.id)
    session.commit()
    return user


def main() -> int:
    missing = [
        name
        for name in ("GRIDOWL_ADMIN_EMAIL", "GRIDOWL_ADMIN_PASSWORD", "GRIDOWL_ORGANIZATION")
        if not os.environ.get(name)
    ]
    if missing:
        print(f"seed: set {', '.join(missing)}")
        return 1
    kind = OrganizationKind(os.environ.get("GRIDOWL_ORGANIZATION_KIND", "supplier"))
    with make_session_factory(make_engine(get_settings().database_url))() as session:
        user = seed_admin(
            session,
            os.environ["GRIDOWL_ORGANIZATION"],
            kind,
            os.environ["GRIDOWL_ADMIN_EMAIL"],
            os.environ["GRIDOWL_ADMIN_PASSWORD"],
        )
    print("seed: admin created" if user else "seed: skipped, a user already exists")
    return 0


if __name__ == "__main__":
    sys.exit(main())
