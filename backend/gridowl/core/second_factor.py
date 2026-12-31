# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Second factor at sign-in: codes of an authenticator app (RFC 6238), and recovery codes.

The secret is stored encrypted, of the recovery codes only hashes. Each code works once.
"""

import base64
import hmac
import secrets
import struct
from datetime import datetime
from urllib.parse import quote

import segno
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from gridowl.core import audit, auth
from gridowl.core import secrets as storage
from gridowl.core.errors import Problem, not_found
from gridowl.core.models import Organization, RecoveryCode, Role, User
from gridowl.core.time import utc_now
from gridowl.settings import Settings

STEP = 30  # seconds
DIGITS = 6
SKEW = 1  # steps that a clock may be off to either side
RECOVERY_CODES = 10


def code_at(secret: str, step: int) -> str:
    """RFC 4226 with the number of the time step as counter."""
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    digest = hmac.digest(key, struct.pack(">Q", step), "sha1")
    offset = digest[-1] & 0x0F
    number = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{number % 10**DIGITS:0{DIGITS}d}"


def _plain(code: str) -> str:
    return "".join(c for c in code.lower() if c.isalnum())


def _step_of(secret: str, code: str, now: datetime) -> int | None:
    current = int(now.timestamp()) // STEP
    for step in range(current - SKEW, current + SKEW + 1):
        if hmac.compare_digest(code_at(secret, step).encode(), code.encode()):
            return step
    return None


def _use(session: Session, settings: Settings, user: User, code: str, now: datetime) -> str | None:
    """How the code was good, or None. It is used up in the same statement that looks whether it
    was used, so two requests at once cannot both have it."""
    assert user.totp_secret
    plain = _plain(code)
    if len(plain) != DIGITS:
        c = RecoveryCode
        query = delete(c).where(c.user_id == user.id, c.code_hash == auth.token_hash(plain))
        used = session.scalar(query.returning(c.id))
        return "recovery_code" if used is not None else None
    step = _step_of(storage.decrypt(settings, user.totp_secret), plain, now)
    if step is None:
        return None
    fresh = or_(User.totp_step.is_(None), User.totp_step < step)
    taken = session.scalar(
        update(User)
        .where(User.id == user.id, fresh)
        .values(totp_step=step)
        .returning(User.id)
        .execution_options(synchronize_session=False)
    )
    session.expire(user, ["totp_step"])
    return "app" if taken is not None else None


def verify(session: Session, settings: Settings, user: User, code: str) -> str:
    """Refuses a wrong code; the failure is in the audit log. The caller commits."""
    way = _use(session, settings, user, code, utc_now())
    if way is None:
        session.rollback()
        audit.record(session, "code_failed", "user_account", user.id, user=user)
        session.commit()
        raise Problem("wrong_code", "the code is wrong or was used", status=422, field="code")
    return way


def _new_codes(session: Session, user: User) -> list[str]:
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"  # without letters that look alike
    codes = ["".join(secrets.choice(alphabet) for _ in range(12)) for _ in range(RECOVERY_CODES)]
    session.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user.id))
    session.add_all(
        RecoveryCode(user_id=user.id, code_hash=auth.token_hash(code)) for code in codes
    )
    return ["-".join(code[i : i + 4] for i in range(0, 12, 4)) for code in codes]


def codes_left(session: Session, user: User) -> int:
    query = select(func.count()).where(RecoveryCode.user_id == user.id)
    return session.scalar(query) or 0


def start(
    session: Session, settings: Settings, user: User, password: str
) -> tuple[str, str, list[str]]:
    """A new secret, its address for the app, and the address as a QR code: rows of 0 and 1.
    Nothing changes at sign-in before the first code is confirmed."""
    if user.second_factor:
        raise Problem("second_factor_on", "it is on already")
    if not auth.verify_password(user.password_hash, password):
        raise Problem("wrong_password", "this is not the password", status=422, field="password")
    secret = base64.b32encode(secrets.token_bytes(20)).decode()
    user.totp_secret, user.totp_step = storage.encrypt(settings, secret), None
    session.commit()
    label = quote(f"gridowl:{user.email}")
    address = f"otpauth://totp/{label}?secret={secret}&issuer=gridowl"
    rows = segno.make(address, error="m", micro=False).matrix
    return secret, address, ["".join(str(cell) for cell in row) for row in rows]


def confirm(session: Session, settings: Settings, user: User, code: str, token: str) -> list[str]:
    """Switch it on with a first code; the other browsers are signed out."""
    if user.second_factor:
        raise Problem("second_factor_on", "it is on already")
    if user.totp_secret is None:
        raise Problem("second_factor_off", "there is no secret yet")
    if len(_plain(code)) != DIGITS:  # recovery codes come only after this
        raise Problem("wrong_code", "a code of the app is needed", status=422, field="code")
    verify(session, settings, user, code)
    user.second_factor_since = utc_now()
    codes = _new_codes(session, user)
    auth.end_sessions(session, user, except_token=token)
    audit.record(session, "second_factor_on", "user_account", user.id, user=user)
    session.commit()
    return codes


def _must_be_on(user: User) -> None:
    if not user.second_factor:
        raise Problem("second_factor_off", "it is not on")


def new_codes(session: Session, settings: Settings, user: User, code: str) -> list[str]:
    _must_be_on(user)
    verify(session, settings, user, code)
    codes = _new_codes(session, user)
    audit.record(session, "recovery_codes", "user_account", user.id, user=user)
    session.commit()
    return codes


def _clear(session: Session, person: User) -> None:
    person.totp_secret = person.totp_step = person.second_factor_since = None
    session.execute(delete(RecoveryCode).where(RecoveryCode.user_id == person.id))


def switch_off(session: Session, settings: Settings, user: User, code: str) -> None:
    _must_be_on(user)
    if user.organization.second_factor_required:
        raise Problem("second_factor_required", "the organization requires it")
    verify(session, settings, user, code)
    _clear(session, user)
    audit.record(session, "second_factor_off", "user_account", user.id, user=user)
    session.commit()


def reset(session: Session, admin: User, user_id: int) -> None:
    """For a lost phone, by an admin. The person is signed out everywhere."""
    person = session.get(User, user_id)
    if person is None or person.organization_id != admin.organization_id:
        raise not_found()
    if person.id == admin.id:  # that asks for a code
        raise Problem("own_second_factor", "the own one is switched off in the account")
    _must_be_on(person)
    _clear(session, person)
    auth.end_sessions(session, person)
    audit.record(session, "second_factor_off", "user_account", person.id, user=admin)
    session.commit()


def reset_by_server(session: Session, email: str) -> None:
    """For who runs the server, when the only admin lost the phone and the recovery codes."""
    person = session.scalar(select(User).where(User.email == email.strip().lower()))
    if person is None:
        raise Problem("not_found", "nobody has this address", status=404)
    _must_be_on(person)
    _clear(session, person)
    auth.end_sessions(session, person)
    audit.record(
        session,
        "second_factor_off",
        "user_account",
        person.id,
        organization_id=person.organization_id,
    )
    session.commit()


def change_rules(
    session: Session, admin: User, second_factor_required: bool, separate_approval: bool
) -> Organization:
    """The rules of an organization about its people."""
    row = admin.organization
    if second_factor_required and not row.second_factor_required and not admin.second_factor:
        raise Problem(
            "second_factor_first", "switch on your own first", field="second_factor_required"
        )
    if separate_approval and not row.separate_approval:
        query = select(func.count()).where(
            User.organization_id == row.id, User.active, User.role != Role.VIEWER
        )
        if (session.scalar(query) or 0) < 2:
            raise Problem("one_person", "nobody else could approve", field="separate_approval")
    after = {
        "second_factor_required": second_factor_required,
        "separate_approval": separate_approval,
    }
    before = {name: getattr(row, name) for name in after}
    if before != after:
        for name, value in after.items():
            setattr(row, name, value)
        audit.record(
            session, "update", "organization", row.id, user=admin, before=before, after=after
        )
        session.commit()
    return row
