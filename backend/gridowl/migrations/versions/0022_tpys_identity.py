# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""tpys identity"""

import sqlalchemy as sa
from alembic import op

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    with op.batch_alter_table("party", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "role",
                sa.Enum(
                    "generator",
                    "wholesale",
                    "retail",
                    name="participantrole",
                    native_enum=False,
                    length=32,
                ),
                nullable=True,
            )
        )

    with op.batch_alter_table("settlement_unit", schema=None) as batch_op:
        batch_op.add_column(sa.Column("tpys_number", sa.Integer(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("settlement_unit", schema=None) as batch_op:
        batch_op.drop_column("tpys_number")

    with op.batch_alter_table("party", schema=None) as batch_op:
        batch_op.drop_column("role")
