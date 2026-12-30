# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""unit instruction"""

import sqlalchemy as sa
from alembic import op

from gridowl.core import db

revision: str = "0025"
down_revision: str | None = "0024"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "unit_instruction",
        sa.Column("settlement_unit_id", sa.Integer(), nullable=False),
        sa.Column("number", sa.String(length=64), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("current", sa.Boolean(), nullable=False),
        sa.Column(
            "regulation",
            sa.Enum("up", "down", name="regulation", native_enum=False, length=32),
            nullable=False,
        ),
        sa.Column("start_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column("end_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column("megawatts", sa.Double(), nullable=False),
        sa.Column("received_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column("organization_id", sa.Integer(), nullable=False),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column("updated_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organization.id"],
            name=op.f("fk_unit_instruction_organization_id_organization"),
        ),
        sa.ForeignKeyConstraint(
            ["settlement_unit_id"],
            ["settlement_unit.id"],
            name=op.f("fk_unit_instruction_settlement_unit_id_settlement_unit"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_unit_instruction")),
        sa.UniqueConstraint(
            "settlement_unit_id",
            "number",
            "version",
            name=op.f("uq_unit_instruction_settlement_unit_id_number_version"),
        ),
    )
    with op.batch_alter_table("unit_instruction", schema=None) as batch_op:
        batch_op.create_index(
            "ix_unit_instruction_current",
            ["settlement_unit_id", "number"],
            unique=True,
            sqlite_where=sa.text("current"),
            postgresql_where=sa.text("current"),
        )
        batch_op.create_index(
            batch_op.f("ix_unit_instruction_organization_id"), ["organization_id"], unique=False
        )


def downgrade() -> None:
    with op.batch_alter_table("unit_instruction", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_unit_instruction_organization_id"))
        batch_op.drop_index(
            "ix_unit_instruction_current",
            sqlite_where=sa.text("current"),
            postgresql_where=sa.text("current"),
        )

    op.drop_table("unit_instruction")
