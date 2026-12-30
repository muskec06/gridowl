# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Imports the models of every module, so that Base.metadata is complete."""

from gridowl.core import models as core
from gridowl.core.db import Base

__all__ = ["Base", "core"]
