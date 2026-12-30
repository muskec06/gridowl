# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""settled imbalance"""

import sqlalchemy as sa
from alembic import op

from gridowl.core import db

revision: str = "0028"
down_revision: str | None = "0027"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "settled_imbalance",
        sa.Column("settlement_id", sa.Integer(), nullable=False),
        sa.Column("hour", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column("matched_mwh", sa.Double(), nullable=False),
        sa.Column("matched_amount", sa.Double(), nullable=False),
        sa.Column("metered_mwh", sa.Double(), nullable=False),
        sa.Column("imbalance_mwh", sa.Double(), nullable=False),
        sa.Column("imbalance_amount", sa.Double(), nullable=False),
        sa.ForeignKeyConstraint(
            ["settlement_id"],
            ["settlement.id"],
            name=op.f("fk_settled_imbalance_settlement_id_settlement"),
        ),
        sa.PrimaryKeyConstraint("settlement_id", "hour", name=op.f("pk_settled_imbalance")),
    )


def downgrade() -> None:
    op.drop_table("settled_imbalance")
