# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The in-process scheduler (D-005): one thread that plans, a few that work."""

import logging
import threading
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from sqlalchemy.orm import Session, sessionmaker

from gridowl.core.heartbeat import Heartbeat
from gridowl.core.time import utc_now
from gridowl.jobs import service
from gridowl.jobs.registry import JobKind
from gridowl.settings import Settings

log = logging.getLogger(__name__)
WORKERS = 3


class Scheduler:
    def __init__(
        self,
        factory: sessionmaker[Session],
        kinds: Mapping[str, JobKind],
        settings: Settings,
        clock: Callable[[], datetime] = utc_now,
        interval: float = 15,
    ) -> None:
        self._factory = factory
        self._kinds = kinds
        self._settings = settings
        self._clock = clock
        self._interval = interval
        # beats after a round that worked, so it also stops when the database is away
        self.heart = Heartbeat(max(120, 4 * interval))
        self._wake = threading.Event()
        self._stopping = False
        self._free = threading.Semaphore(WORKERS)
        self._pool = ThreadPoolExecutor(WORKERS, thread_name_prefix="job")
        self._thread = threading.Thread(target=self._loop, name="scheduler", daemon=True)

    def start(self) -> None:
        with self._factory() as session:
            service.close_interrupted(session)
        self.heart.beat()
        self._thread.start()

    def stop(self) -> None:
        """Start nothing new and wait for the runs in progress."""
        self._stopping = True
        self._wake.set()
        self._thread.join()
        self._pool.shutdown(wait=True)

    def wake(self) -> None:
        """Look at the queue now, for example after "Run now"."""
        self._wake.set()

    def _loop(self) -> None:
        while not self._stopping:
            self._wake.clear()
            try:
                self._tick()
                self.heart.beat()
            except Exception:  # for example a database that is away for a moment
                log.exception("scheduler tick failed")
            self._wake.wait(self._interval)

    def _tick(self) -> None:
        with self._factory() as session:
            now = self._clock()
            service.ensure_jobs(session, self._kinds, now)
            service.queue_due(session, self._kinds, now)
            while not self._stopping and self._free.acquire(blocking=False):
                run_id = service.claim(session, now)
                if run_id is None:
                    self._free.release()
                    return
                self._pool.submit(self._work, run_id)

    def _work(self, run_id: int) -> None:
        try:
            service.execute(self._factory, self._kinds, self._settings, run_id, self._clock())
        except Exception:
            log.exception("job run %s could not be closed", run_id)
        finally:
            self._free.release()
            self._wake.set()
