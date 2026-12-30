# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Every job kind of the application."""

from gridowl.core.jobs import SESSION_CLEANUP
from gridowl.jobs.registry import JobKind
from gridowl.metering.jobs import FILL_GAPS, METER_SYNC

JOB_KINDS: dict[str, JobKind] = {
    kind.name: kind for kind in (METER_SYNC, FILL_GAPS, SESSION_CLEANUP)
}
