# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""invoices and collateral"""

import sqlalchemy as sa
from alembic import op

from gridowl.core import db

revision: str = "0029"
down_revision: str | None = "0028"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "collateral_state",
        sa.Column("party_id", sa.Integer(), nullable=False),
        sa.Column("required", sa.Double(), nullable=False),
        sa.Column("posted", sa.Double(), nullable=False),
        sa.Column("complete_by", db.UtcDateTime(timezone=True), nullable=True),
        sa.Column("since", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column("checked_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column("organization_id", sa.Integer(), nullable=False),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column("updated_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organization.id"],
            name=op.f("fk_collateral_state_organization_id_organization"),
        ),
        sa.ForeignKeyConstraint(
            ["party_id"], ["party.id"], name=op.f("fk_collateral_state_party_id_party")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_collateral_state")),
    )
    with op.batch_alter_table("collateral_state", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_collateral_state_organization_id"), ["organization_id"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_collateral_state_party_id"), ["party_id"], unique=False
        )

    op.create_table(
        "settlement_invoice",
        sa.Column("party_id", sa.Integer(), nullable=False),
        sa.Column("number", sa.String(length=64), nullable=False),
        sa.Column("period", sa.Date(), nullable=False),
        sa.Column("version", sa.Date(), nullable=False),
        sa.Column("issued_on", sa.Date(), nullable=False),
        sa.Column("due_on", sa.Date(), nullable=False),
        sa.Column("paid", sa.Boolean(), nullable=False),
        sa.Column("total", sa.Double(), nullable=False),
        sa.Column("items", sa.JSON(), nullable=False),
        sa.Column("organization_id", sa.Integer(), nullable=False),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column("updated_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organization.id"],
            name=op.f("fk_settlement_invoice_organization_id_organization"),
        ),
        sa.ForeignKeyConstraint(
            ["party_id"], ["party.id"], name=op.f("fk_settlement_invoice_party_id_party")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_settlement_invoice")),
        sa.UniqueConstraint(
            "party_id", "number", name=op.f("uq_settlement_invoice_party_id_number")
        ),
    )
    with op.batch_alter_table("settlement_invoice", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_settlement_invoice_organization_id"), ["organization_id"], unique=False
        )


def downgrade() -> None:
    with op.batch_alter_table("settlement_invoice", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_settlement_invoice_organization_id"))

    op.drop_table("settlement_invoice")
    with op.batch_alter_table("collateral_state", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_collateral_state_party_id"))
        batch_op.drop_index(batch_op.f("ix_collateral_state_organization_id"))

    op.drop_table("collateral_state")
