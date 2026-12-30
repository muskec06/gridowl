# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Housekeeping."""

from gridowl.core.auth import delete_expired
from gridowl.jobs.registry import JobContext, JobKind


def _session_cleanup(context: JobContext) -> dict[str, int]:
    return {"deleted": delete_expired(context.session, context.settings)}


SESSION_CLEANUP = JobKind("session-cleanup", _session_cleanup, schedule="03:40", by_day=False)
