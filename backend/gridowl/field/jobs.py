# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Housekeeping of the raw values."""

from datetime import timedelta

from gridowl.field import service
from gridowl.jobs.registry import JobContext, JobKind


def _cleanup(context: JobContext) -> dict[str, int]:
    before = context.now - timedelta(days=context.settings.field_raw_days)
    return {"deleted": service.forget_raw(context.session, context.organization_id, before)}


FIELD_CLEANUP = JobKind("field-cleanup", _cleanup, schedule="03:50", by_day=False)
