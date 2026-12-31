# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Imports the models of every module, so that Base.metadata is complete."""

from gridowl.connectors import models as connectors
from gridowl.core import models as core
from gridowl.core.db import Base
from gridowl.field import models as field
from gridowl.forecast import models as forecast
from gridowl.generation import models as generation
from gridowl.jobs import models as jobs
from gridowl.market import models as market
from gridowl.metering import models as metering
from gridowl.notify import models as notify
from gridowl.offers import models as offers
from gridowl.schedules import models as schedules
from gridowl.settlement import models as settlement
from gridowl.weather import models as weather

__all__ = [
    "Base",
    "connectors",
    "core",
    "field",
    "forecast",
    "generation",
    "jobs",
    "market",
    "metering",
    "notify",
    "offers",
    "schedules",
    "settlement",
    "weather",
]
