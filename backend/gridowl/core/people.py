# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Organizations and their people. Nobody but the person ever knows a password: an admin makes a
link, the person chooses."""

import secrets
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from gridowl.core import audit, auth
from gridowl.core.errors import Problem, not_found
from gridowl.core.models import Invitation, Organization, OrganizationKind, Role, User
from gridowl.core.time import utc_now

VALID = timedelta(days=3)


def _own(session: Session, user_id: int, admin: User) -> User:
    person = session.get(User, user_id)
    if person is None or person.organization_id != admin.organization_id:
        raise not_found()
    return person


def _add(
    session: Session,
    organization: Organization,
    email: str,
    name: str,
    role: Role,
    by: User | None,
) -> User:
    email = email.strip().lower()
    person = User(
        organization_id=organization.id, email=email, name=name, role=role, password_hash=""
    )
    session.add(person)
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        raise Problem("email_taken", "the address is in use", field="email") from None
    after = {"name": name, "role": role}
    audit.record(
        session,
        "create",
        "user_account",
        person.id,
        user=by,
        organization_id=organization.id,
        after=after,
    )
    return person


def _link(session: Session, person: User, now: datetime) -> str:
    """The secret part of the link; a link made before ends."""
    token = secrets.token_urlsafe(32)
    session.execute(delete(Invitation).where(Invitation.user_id == person.id))
    session.add(
        Invitation(user_id=person.id, token_hash=auth.token_hash(token), expires_at=now + VALID)
    )
    return token


def add_person(
    session: Session, admin: User, email: str, name: str, role: Role
) -> tuple[User, str]:
    person = _add(session, admin.organization, email, name, role, admin)
    token = _link(session, person, utc_now())
    session.commit()
    return person, token


def invite_again(session: Session, admin: User, user_id: int) -> str:
    """For a lost link or a forgotten password; the old password works until the new one."""
    person = _own(session, user_id, admin)
    if not person.active:
        raise Problem("person_inactive", "the person is switched off")
    token = _link(session, person, utc_now())
    audit.record(session, "invite", "user_account", person.id, user=admin)
    session.commit()
    return token


def change_person(
    session: Session, admin: User, user_id: int, name: str, role: Role, active: bool
) -> User:
    """People are switched off, never deleted: the audit log names them."""
    person = _own(session, user_id, admin)
    if person.id == admin.id and (role, active) != (person.role, person.active):
        # so an organization always keeps an admin
        raise Problem("own_account", "nobody changes the own role", status=422, field="role")
    before = {"name": person.name, "role": person.role, "active": person.active}
    person.name, person.role, person.active = name, role, active
    after = {"name": name, "role": role, "active": active}
    changed = {key for key in after if after[key] != before[key]}
    if not active:
        auth.end_sessions(session, person)
        session.execute(delete(Invitation).where(Invitation.user_id == person.id))
    if changed:
        audit.record(
            session,
            "update",
            "user_account",
            person.id,
            user=admin,
            before={key: before[key] for key in changed},
            after={key: after[key] for key in changed},
        )
    session.commit()
    return person


def choose_password(session: Session, token: str, password: str, now: datetime) -> User:
    """Use a link, once. Whoever was signed in as the person is signed out."""
    found = session.scalar(
        select(Invitation).where(Invitation.token_hash == auth.token_hash(token))
    )
    person = session.get(User, found.user_id) if found else None
    if not (found and person and person.active and person.organization.active) or (
        found.expires_at < now
    ):
        raise Problem("link_ended", "the link was used, replaced or is too old", status=404)
    try:
        person.password_hash = auth.hash_password(password)
    except ValueError as error:
        raise Problem("password_short", str(error), status=422, field="password") from None
    session.delete(found)
    auth.end_sessions(session, person)
    audit.record(session, "change_password", "user_account", person.id, user=person)
    session.commit()
    return person


def create_organization(
    session: Session, name: str, kind: OrganizationKind, email: str, person: str
) -> tuple[Organization, str]:
    """A new organization with its first admin, who gets the link."""
    organization = Organization(name=name, kind=kind)
    session.add(organization)
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        raise Problem("duplicate", "an organization has this name", field="name") from None
    admin = _add(session, organization, email, person, Role.ADMIN, None)
    token = _link(session, admin, utc_now())
    audit.record(
        session, "create", "organization", organization.id, organization_id=organization.id
    )
    session.commit()
    return organization, token


def link_for(session: Session, email: str) -> str:
    """For who runs the server, when the only admin forgot the password."""
    person = session.scalar(select(User).where(User.email == email.strip().lower()))
    if person is None or not person.active:
        raise Problem("not_found", "nobody has this address", status=404)
    token = _link(session, person, utc_now())
    audit.record(
        session, "invite", "user_account", person.id, organization_id=person.organization_id
    )
    session.commit()
    return token


def set_active(session: Session, organization_id: int, active: bool) -> Organization:
    """An organization that is off: nobody signs in, no job runs, all data stays."""
    organization = session.get(Organization, organization_id)
    if organization is None:
        raise not_found()
    if not active and organization_id == auth.host_organization_id(session):
        raise Problem("host", "the organization that runs the installation stays on")
    organization.active = active
    action = "switch_on" if active else "switch_off"
    audit.record(session, action, "organization", organization_id, organization_id=organization_id)
    session.commit()
    return organization
