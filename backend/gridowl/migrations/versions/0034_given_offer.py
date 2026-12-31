# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""offers that were really given without gridowl"""

import sqlalchemy as sa
from alembic import op

from gridowl.core import db

revision: str = "0034"
down_revision: str | None = "0033"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "given_offer",
        sa.Column("settlement_unit_id", sa.Integer(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("lots", sa.JSON(), nullable=False),
        sa.Column("organization_id", sa.Integer(), nullable=False),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column("updated_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organization.id"],
            name=op.f("fk_given_offer_organization_id_organization"),
        ),
        sa.ForeignKeyConstraint(
            ["settlement_unit_id"],
            ["settlement_unit.id"],
            name=op.f("fk_given_offer_settlement_unit_id_settlement_unit"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_given_offer")),
        sa.UniqueConstraint(
            "settlement_unit_id", "day", name=op.f("uq_given_offer_settlement_unit_id_day")
        ),
    )
    op.create_index(op.f("ix_given_offer_organization_id"), "given_offer", ["organization_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_given_offer_organization_id"), table_name="given_offer")
    op.drop_table("given_offer")
