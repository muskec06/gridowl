# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""One thread that looks for news and sends mail. Apart from the scheduler: a slow mail server must
not hold up a job, and a job every half minute would bury the history of the others."""

import logging
import threading
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from gridowl.connectors import service as connectors
from gridowl.core.auth import host_organization_id
from gridowl.core.heartbeat import Heartbeat
from gridowl.core.models import Organization
from gridowl.core.time import utc_now
from gridowl.notify import events, service
from gridowl.settings import Settings

log = logging.getLogger(__name__)
SETTLED = timedelta(minutes=10)  # by then the scheduler has made up for a stop


class Watcher:
    def __init__(
        self,
        factory: sessionmaker[Session],
        settings: Settings,
        clock: Callable[[], datetime] = utc_now,
        interval: float = 30,
    ) -> None:
        self._factory = factory
        self._settings = settings
        self._started: datetime | None = None
        self._notifier = connectors.notifier(settings)
        self._clock = clock
        self._interval = interval
        # a slow mail server can hold up a round for minutes
        self.heart = Heartbeat(max(900, 4 * interval))
        self._stopping = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="watcher", daemon=True)

    def start(self) -> None:
        self.heart.beat()
        self._thread.start()

    def stop(self) -> None:
        self._stopping.set()
        self._thread.join()

    def _loop(self) -> None:
        while not self._stopping.is_set():
            try:
                self.look()
                self.heart.beat()
            except Exception:  # for example a database that is away for a moment
                log.exception("watcher failed")
            self._stopping.wait(self._interval)

    def look(self) -> None:
        """One round over every organization; trouble with one does not hide the others."""
        now = self._clock()
        started = self._started = self._started or now
        with self._factory() as session:
            active = session.scalars(select(Organization.id).where(Organization.active)).all()
        for organization_id in active:
            with self._factory() as session:
                try:
                    found = events.current(session, organization_id, now)
                    if organization_id == host_organization_id(session):
                        found += events.of_installation(session, self._settings, now)
                    if now - started > SETTLED:
                        found += events.of_jobs(session, organization_id, now)
                    by_mail = self._notifier is not None
                    service.record(session, organization_id, found, now, by_mail)
                except Exception:
                    log.exception("watcher failed for organization %s", organization_id)
        if self._notifier:
            with self._factory() as session:
                service.deliver(session, self._notifier, now)
