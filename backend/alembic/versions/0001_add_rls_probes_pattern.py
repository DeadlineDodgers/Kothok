"""Add rls_probes table demonstrating tenant RLS pattern.

Revision ID: 0001_rls_probes
Revises:
Create Date: 2026-12-17 06:32:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.core.rls import disable_rls_sql, enable_rls_sql

revision: str = "0001_rls_probes"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "rls_probes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rls_probes")),
    )
    op.create_index(
        "ix_rls_probes_workspace_id_id",
        "rls_probes",
        ["workspace_id", "id"],
        unique=False,
    )
    for stmt in enable_rls_sql("rls_probes"):
        op.execute(stmt)


def downgrade() -> None:
    for stmt in disable_rls_sql("rls_probes"):
        op.execute(stmt)
    op.drop_index("ix_rls_probes_workspace_id_id", table_name="rls_probes")
    op.drop_table("rls_probes")
