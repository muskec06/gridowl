# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from gridowl.conftest import SignIn
from gridowl.core.models import AuditLog, Locale, Role, User
from gridowl.core.time import day_hours, day_start
from gridowl.forecast.models import ForecastRun, ForecastValue, Method
from gridowl.job_kinds import JOB_KINDS
from gridowl.jobs.models import Job, JobRun, RunState
from gridowl.metering.models import SettlementUnit
from gridowl.notify import api, texts
from gridowl.notify.models import Kind, MailState, Notification
from gridowl.notify.watcher import Watcher
from gridowl.offers.models import Offer, OfferSource, OfferState
from gridowl.settings import Settings
from sim.demo.seed import seed_master_data
from sim.mail.server import MailSimulator

TODAY, DAY = date(2026, 3, 10), date(2026, 3, 11)


class Clock:
    now = day_start(TODAY) + timedelta(hours=8)

    def at(self, hour: float, day: date = TODAY) -> None:
        self.now = day_start(day) + timedelta(hours=hour)

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    clock = Clock()
    monkeypatch.setattr(api, "utc_now", clock)
    return clock


@pytest.fixture
def mail() -> Iterator[MailSimulator]:
    with MailSimulator() as server:
        yield server


@pytest.fixture
def watcher(session: Session, settings: Settings, clock: Clock, mail: MailSimulator) -> Watcher:
    factory = sessionmaker(session.get_bind(), expire_on_commit=False)
    changed = settings.model_copy(update={"smtp_port": mail.port})
    return Watcher(factory, changed, clock)


@pytest.fixture
def user(session: Session, sign_in: SignIn, settings: Settings) -> User:
    user = sign_in(Role.OPERATOR)
    seed_master_data(session, user, settings)
    return user


@pytest.fixture
def unit(session: Session, user: User) -> SettlementUnit:
    query = select(SettlementUnit).where(SettlementUnit.name == "Demo Portfolio")
    return session.scalars(query).one()


def _forecast(session: Session, unit: SettlementUnit, issued: datetime, method: Method) -> None:
    run = ForecastRun(
        organization_id=unit.organization_id,
        settlement_unit_id=unit.id,
        day=DAY,
        issued_at=issued,
        method=method,
        input_hash="0" * 64,
        known_until=issued,
        filled_share=0,
        correction=1,
        values=[ForecastValue(hour=h, mwh=7.77, uncorrected_mwh=7.77) for h in day_hours(DAY)],
    )
    session.add(run)
    session.commit()


def _kinds(session: Session, user: User) -> list[str]:
    session.expire_all()
    n = Notification
    return [
        str(kind)
        for kind in session.scalars(select(n.kind).where(n.user_id == user.id).order_by(n.id))
    ]


def test_each_event_is_told_once_a_day(
    session: Session, unit: SettlementUnit, user: User, watcher: Watcher, clock: Clock
) -> None:
    watcher.look()
    assert _kinds(session, user) == []  # late readings and offers are not urgent at eight
    # a forecast of yesterday evening is no news
    _forecast(session, unit, day_start(TODAY) - timedelta(hours=1), Method.MODEL)
    watcher.look()
    assert _kinds(session, user) == []
    _forecast(session, unit, clock(), Method.MODEL)
    watcher.look()
    watcher.look()
    assert _kinds(session, user) == ["forecast_ready"]
    # the target times are 10:00 for readings and 12:00 for the approval: an hour before
    clock.at(8.99)
    watcher.look()
    assert len(_kinds(session, user)) == 1
    clock.at(9)
    _forecast(session, unit, clock(), Method.WEEK_MEAN)
    watcher.look()
    assert _kinds(session, user)[1:] == ["forecast_fallback", "readings_late"]
    for hour in (10.99, 11, 12, 23.9):
        clock.at(hour)
        watcher.look()
        assert ("offer_due" in _kinds(session, user)) == (hour >= 11)
    assert len(_kinds(session, user)) == 4
    clock.at(9.5, DAY)
    watcher.look()
    assert _kinds(session, user)[4:] == ["readings_late"]


def test_an_approved_offer_is_not_due(
    session: Session, unit: SettlementUnit, user: User, watcher: Watcher, clock: Clock
) -> None:
    offer = Offer(
        organization_id=unit.organization_id,
        settlement_unit_id=unit.id,
        day=DAY,
        version=1,
        state=OfferState.APPROVED,
        source=OfferSource.MANUAL,
    )
    session.add(offer)
    session.commit()
    clock.at(11.5)
    watcher.look()
    assert _kinds(session, user) == ["readings_late"]


def test_a_failed_job_is_told_by_its_name(
    session: Session, user: User, watcher: Watcher, clock: Clock, mail: MailSimulator
) -> None:
    jobs = [
        Job(organization_id=user.organization_id, kind=kind, schedule="01:00")
        for kind in ("meter-sync", "fill-gaps")
    ]
    session.add_all(jobs)
    session.flush()
    for job, finished, backfill in (
        (jobs[0], clock(), False),
        (jobs[0], clock(), False),
        (jobs[1], clock(), True),
        (jobs[1], day_start(TODAY) - timedelta(hours=1), False),
    ):
        session.add(
            JobRun(
                job_id=job.id,
                target_day=TODAY,
                backfill=backfill,
                state=RunState.FAILED,
                finished_at=finished,
            )
        )
    session.commit()
    watcher.look()
    assert _kinds(session, user) == ["job_failed"]
    assert "Sayaç okumalarını al" in mail.messages[0].text


def test_mail_in_the_readers_language_without_values(
    session: Session,
    unit: SettlementUnit,
    user: User,
    watcher: Watcher,
    clock: Clock,
    mail: MailSimulator,
    sign_in: SignIn,
) -> None:
    other = sign_in(Role.VIEWER)
    other.locale = Locale.EN
    clock.at(11)
    _forecast(session, unit, clock(), Method.MODEL)
    watcher.look()
    watcher.look()
    turkish, english = mail.messages
    assert (turkish.to, english.to) == (user.email, other.email)
    assert turkish.subject == "gridowl: 3 bildirim"
    assert "- Demo Portfolio, teslim günü 11.03.2026: tahmin hazır.\n" in turkish.text
    assert "no approved offer, target time 12:00.\n" in english.text
    for message in mail.messages:
        assert "7.77" not in message.text
        assert "7,77" not in message.text
        assert "MWh" not in message.text
    states = session.scalars(select(Notification.mail)).all()
    assert set(states) == {MailState.SENT}
    log = select(AuditLog).where(AuditLog.action == "send_mail")
    assert len(session.scalars(log).all()) == 2


def test_a_mail_server_that_is_away_is_asked_again(
    session: Session, unit: SettlementUnit, user: User, settings: Settings, clock: Clock
) -> None:
    factory = sessionmaker(session.get_bind(), expire_on_commit=False)
    with MailSimulator() as server:
        port = server.port
    watcher = Watcher(factory, settings.model_copy(update={"smtp_port": port}), clock)
    _forecast(session, unit, clock(), Method.MODEL)

    def state() -> MailState | None:
        watcher.look()
        session.expire_all()
        ready = Notification.kind == Kind.FORECAST_READY
        return session.scalar(select(Notification.mail).where(ready))

    assert state() is MailState.PENDING
    with MailSimulator(port) as server:
        assert state() is MailState.SENT
        assert len(server.messages) == 1

    # old news is not sent any more
    row = session.scalars(select(Notification)).one()
    row.mail = MailState.PENDING
    session.commit()
    clock.at(10.5)
    assert state() is MailState.FAILED


def test_a_person_chooses(
    client: TestClient,
    session: Session,
    unit: SettlementUnit,
    user: User,
    watcher: Watcher,
    clock: Clock,
    mail: MailSimulator,
) -> None:
    url = "/api/notification-settings"
    assert client.get(url).json() == {"email": True, "muted": [], "mail_server": True}
    chosen = {"email": False, "muted": ["readings_late"]}
    assert client.put(url, json=chosen).json() == chosen | {"mail_server": True}
    assert client.put(url, json={"email": False, "muted": ["other"]}).status_code == 422
    clock.at(11)
    _forecast(session, unit, clock(), Method.MODEL)
    watcher.look()
    assert _kinds(session, user) == ["forecast_ready", "offer_due"]
    assert not mail.messages

    listed = client.get("/api/notifications").json()
    assert listed["unread"] == 2
    assert [item["kind"] for item in listed["items"]] == ["offer_due", "forecast_ready"]
    assert listed["items"][1]["data"] == {
        "unit": "Demo Portfolio",
        "unit_id": unit.id,
        "day": str(DAY),
    }
    oldest = listed["items"][1]["id"]
    assert client.post("/api/notifications/read", json={"up_to": oldest}).status_code == 204
    assert client.get("/api/notifications").json()["unread"] == 1


def test_nobody_reads_the_news_of_others(
    client: TestClient,
    session: Session,
    unit: SettlementUnit,
    watcher: Watcher,
    clock: Clock,
    sign_in: SignIn,
) -> None:
    _forecast(session, unit, clock(), Method.MODEL)
    watcher.look()
    sign_in(Role.VIEWER)
    assert client.get("/api/notifications").json() == {"unread": 0, "items": []}
    client.post("/api/notifications/read", json={"up_to": 10**6})
    session.expire_all()
    assert session.scalars(select(Notification)).one().read_at is None


def test_every_text_exists() -> None:
    for locale in Locale:
        assert set(texts.TITLES[locale]) == set(texts.LINES[locale]) == set(Kind)
        assert set(texts.JOBS[locale]) == set(JOB_KINDS)
    row = Notification(
        kind=Kind.OFFER_DUE,
        data={
            "unit": "A {day}",
            "day": "2026-03-11",
            "due_at": datetime(2026, 3, 10, 9, tzinfo=UTC).isoformat(),
        },
    )
    assert "A {day}, teslim günü 11.03.2026" in texts.line(row, Locale.TR)
