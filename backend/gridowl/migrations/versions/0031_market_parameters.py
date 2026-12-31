# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""market parameters; offers take their prices from them"""

import sqlalchemy as sa
from alembic import op

revision: str = "0031"
down_revision: str | None = "0030"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "market_parameter",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("value", sa.Double(), nullable=False),
        sa.Column("source", sa.String(length=200), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_market_parameter")),
        sa.UniqueConstraint("kind", "valid_from", name=op.f("uq_market_parameter_kind_valid_from")),
    )
    with op.batch_alter_table("offer_settings") as batch:
        batch.drop_column("max_price")
        batch.drop_column("min_price")


def downgrade() -> None:
    with op.batch_alter_table("offer_settings") as batch:
        batch.add_column(sa.Column("min_price", sa.Double(), nullable=True))
        batch.add_column(sa.Column("max_price", sa.Double(), nullable=True))
    op.drop_table("market_parameter")
