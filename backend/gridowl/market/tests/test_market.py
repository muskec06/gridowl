# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from collections.abc import Sequence
from datetime import date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gridowl.conftest import SignIn, SimClock
from gridowl.connectors.base import MarketPrice, SystemDirection
from gridowl.core.models import Organization, Role
from gridowl.core.time import day_hours, day_start, market_day_period
from gridowl.job_kinds import JOB_KINDS
from gridowl.jobs.registry import JobContext
from gridowl.market import service
from gridowl.market.models import MarketValue, Series
from gridowl.market.service import Stored
from gridowl.settings import Settings

HOUR, DAY = timedelta(hours=1), timedelta(days=1)
TODAY = date(2026, 4, 10)
NOW = day_start(TODAY) + 14 * HOUR


def _prices(values: Sequence[float], *, final: bool = True) -> list[MarketPrice]:
    return [
        MarketPrice(hour, value, final)
        for hour, value in zip(day_hours(TODAY), values, strict=False)
    ]


def _versions(session: Session, hour: datetime) -> list[tuple[int, float, bool, bool, datetime]]:
    m = MarketValue
    rows = session.scalars(select(m).where(m.hour == hour).order_by(m.version))
    return [(r.version, r.value, r.final, r.current, r.received_at) for r in rows]


def test_a_correction_is_a_new_version(session: Session) -> None:
    first, second, _ = day_hours(TODAY)[:3]
    assert service.store(session, Series.PTF, _prices([10, 20], final=False), NOW) == Stored(2, 0)
    assert service.store(session, Series.PTF, _prices([10, 20], final=False), NOW) == Stored()
    later = NOW + HOUR
    # one price is confirmed, one corrected, one is late
    assert service.store(session, Series.PTF, _prices([10, 21, 30]), later) == Stored(1, 2)
    assert _versions(session, first) == [(1, 10, False, False, NOW), (2, 10, True, True, later)]
    assert _versions(session, second)[1][:4] == (2, 21, True, True)
    # a provisional value that comes after the final one is old news
    assert service.store(session, Series.PTF, _prices([9], final=False), later) == Stored()
    known = service.hours(session, day_hours(TODAY)[:4])
    assert [(hour.ptf, hour.ptf_final) for hour in known] == [
        (10, True),
        (21, True),
        (30, True),
        (None, False),
    ]


def test_series_do_not_mix(session: Session) -> None:
    service.store(session, Series.PTF, _prices([10]), NOW)
    service.store(session, Series.SMF, _prices([12]), NOW)
    service.store(session, Series.DIRECTION, _prices([-1, 0, 1]), NOW)
    rows = service.hours(session, day_hours(TODAY)[:3])
    assert (rows[0].ptf, rows[0].smf) == (10, 12)
    assert [row.direction for row in rows] == [
        SystemDirection.DEFICIT,
        SystemDirection.BALANCED,
        SystemDirection.SURPLUS,
    ]


def _run(
    kind: str,
    session: Session,
    organization: Organization,
    settings: Settings,
    now: datetime,
    *,
    backfill: bool = False,
) -> tuple[dict[str, int], JobContext]:
    context = JobContext(
        session=session,
        settings=settings,
        organization_id=organization.id,
        day=market_day_period(now)[0],
        now=now,
        backfill=backfill,
        parameters={"days_back": 2, "history_days": 90},
    )
    return JOB_KINDS[kind].function(context), context


def test_day_ahead_job(
    session: Session,
    organization: Organization,
    settings: Settings,
    sim_http: TestClient,
    sim_clock: SimClock,
) -> None:
    counts, _ = _run("market-day-ahead", session, organization, settings, sim_clock.now)
    assert counts == {"new": 91 * 24, "changed": 0}  # tomorrow is not out
    tomorrow = day_hours(TODAY + DAY)
    sim_clock.now = day_start(TODAY) + timedelta(hours=13, minutes=50)
    counts, _ = _run("market-day-ahead", session, organization, settings, sim_clock.now)
    assert counts == {"new": 24, "changed": 0}
    assert not any(hour.ptf_final for hour in service.hours(session, tomorrow))
    sim_clock.now += HOUR
    counts, _ = _run("market-day-ahead", session, organization, settings, sim_clock.now)
    assert counts == {"new": 0, "changed": 24}
    assert all(hour.ptf_final for hour in service.hours(session, tomorrow))


def test_balancing_job_takes_late_and_corrected_prices(
    session: Session,
    organization: Organization,
    settings: Settings,
    sim_http: TestClient,
    sim_clock: SimClock,
) -> None:
    corrected = 0
    _run("market-balancing", session, organization, settings, sim_clock.now)
    before = service.hours(session, day_hours(TODAY))
    assert [hour.smf is not None for hour in before] == [True] * 5 + [False] * 19
    for _ in range(40):
        sim_clock.now += DAY
        counts, _ = _run("market-balancing", session, organization, settings, sim_clock.now)
        assert counts["new"] == 2 * 24  # price and direction of the hours that came since
        corrected += counts["changed"]
    assert corrected > 0
    versions = select(func.count()).select_from(MarketValue).where(~MarketValue.current)
    assert session.scalar(versions) == corrected

    # one past day on request
    counts, _ = _run(
        "market-balancing",
        session,
        organization,
        settings,
        day_start(date(2025, 6, 1)),
        backfill=True,
    )
    assert counts == {"new": 48, "changed": 0}


def test_a_refused_login_is_reported(
    session: Session, organization: Organization, settings: Settings, sim_http: TestClient
) -> None:
    wrong = settings.model_copy(update={"transparency_password": "no"})
    counts, context = _run("market-day-ahead", session, organization, wrong, NOW)
    assert (counts, context.error) == ({"new": 0, "changed": 0}, "connector_login")


def test_a_day_with_the_means_of_its_month(
    client: TestClient, session: Session, sign_in: SignIn
) -> None:
    assert client.get("/api/market", params={"day": "2026-04-10"}).status_code == 401
    sign_in(Role.VIEWER)
    other = [
        MarketPrice(day_start(day), 1000)
        for day in (date(2026, 3, 31), date(2026, 4, 1), date(2026, 5, 1))
    ]
    service.store(session, Series.PTF, other, NOW)
    service.store(session, Series.PTF, _prices([10, 20], final=False), NOW)
    service.store(session, Series.PTF, _prices([30]), NOW)  # the old version must not count
    service.store(session, Series.DIRECTION, _prices([-1]), NOW)
    session.commit()
    answer = client.get("/api/market", params={"day": "2026-04-10"}).json()
    assert len(answer["hours"]) == 24
    assert answer["hours"][0] == {
        "hour": "2026-04-09T21:00:00Z",
        "ptf": 30,
        "ptf_final": True,
        "smf": None,
        "direction": "deficit",
        "operator_smf": None,
        "operator_differs": False,
    }
    assert answer["hours"][1]["ptf_final"] is False
    assert answer["ptf_month"] == {"value": 350, "hours": 3}
    assert answer["smf_month"] == {"value": None, "hours": 0}
