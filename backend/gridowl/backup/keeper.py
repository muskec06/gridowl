# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""One thread that makes the nightly backup. Apart from the jobs: they belong to an organization,
a backup to the installation."""

import logging
import threading
from collections.abc import Callable
from datetime import datetime, timedelta

from gridowl.backup import service
from gridowl.core.heartbeat import Heartbeat
from gridowl.core.time import utc_now
from gridowl.settings import Settings

log = logging.getLogger(__name__)
AGAIN = timedelta(minutes=15)  # after a failure


class Keeper:
    def __init__(
        self,
        settings: Settings,
        clock: Callable[[], datetime] = utc_now,
        interval: float = 60,
    ) -> None:
        self._settings = settings
        self._clock = clock
        self._interval = interval
        # a backup may take a while
        self.heart = Heartbeat(max(3600, 4 * interval))
        self.failed_at: datetime | None = None
        self._asked = threading.Event()
        self._wake = threading.Event()
        self._stopping = False
        self._thread = threading.Thread(target=self._loop, name="keeper", daemon=True)

    @property
    def busy(self) -> bool:
        return self._asked.is_set()

    def start(self) -> None:
        self.heart.beat()
        self._thread.start()

    def stop(self) -> None:
        self._stopping = True
        self._wake.set()
        self._thread.join()

    def ask(self) -> None:
        """Make one now."""
        self._asked.set()
        self._wake.set()

    def _loop(self) -> None:
        while not self._stopping:
            self._wake.clear()
            self.look()
            self.heart.beat()
            self._wake.wait(self._interval)

    def look(self) -> None:
        now = self._clock()
        waiting = self.failed_at is not None and now - self.failed_at < AGAIN
        try:
            if self._asked.is_set() or (service.due(self._settings, now) and not waiting):
                service.create(self._settings, now)
                service.thin_out(self._settings)
                self.failed_at = None
        except Exception:  # a full disk, a database that is away
            log.exception("backup failed")
            self.failed_at = now
        finally:
            self._asked.clear()
