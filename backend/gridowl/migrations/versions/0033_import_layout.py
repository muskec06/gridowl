# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""layouts of meter workbooks"""

import sqlalchemy as sa
from alembic import op

from gridowl.core import db

revision: str = "0033"
down_revision: str | None = "0032"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "import_layout",
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("spec", sa.JSON(), nullable=False),
        sa.Column("organization_id", sa.Integer(), nullable=False),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column("updated_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organization.id"],
            name=op.f("fk_import_layout_organization_id_organization"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_import_layout")),
        sa.UniqueConstraint(
            "organization_id", "name", name=op.f("uq_import_layout_organization_id_name")
        ),
    )
    op.create_index(op.f("ix_import_layout_organization_id"), "import_layout", ["organization_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_import_layout_organization_id"), table_name="import_layout")
    op.drop_table("import_layout")
