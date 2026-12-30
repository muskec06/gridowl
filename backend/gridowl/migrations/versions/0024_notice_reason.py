# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""notice reason"""

import sqlalchemy as sa
from alembic import op

revision: str = "0024"
down_revision: str | None = "0023"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    with op.batch_alter_table("schedule_sending", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "reason",
                sa.Enum(
                    "source",
                    "climate",
                    "own_use",
                    "force_majeure",
                    "external",
                    "safety",
                    name="shortfall",
                    native_enum=False,
                    length=32,
                ),
                nullable=True,
            )
        )
        batch_op.add_column(sa.Column("explanation", sa.String(length=250), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("schedule_sending", schema=None) as batch_op:
        batch_op.drop_column("explanation")
        batch_op.drop_column("reason")
