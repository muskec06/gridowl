# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Alembic environment."""

from alembic import context
from sqlalchemy import text

from gridowl.core.db import make_engine
from gridowl.models import Base
from gridowl.settings import get_settings


def run() -> None:
    url: str = context.config.attributes.get("database_url") or get_settings().database_url
    engine = make_engine(url)
    with engine.connect() as connection:
        sqlite = connection.dialect.name == "sqlite"
        if sqlite:
            # a batch change makes the table anew, and the old one cannot be dropped while rows
            # point to it; the switch works only outside a transaction
            connection.execute(text("PRAGMA foreign_keys=OFF"))
            connection.rollback()
        context.configure(
            connection=connection,
            target_metadata=Base.metadata,
            render_as_batch=True,
            compare_type=True,
            user_module_prefix="db.",
        )
        with context.begin_transaction():
            context.run_migrations()
            if sqlite and (broken := connection.execute(text("PRAGMA foreign_key_check")).all()):
                raise RuntimeError(f"rows point to nothing after the migration: {broken[:5]}")
    engine.dispose()


run()
